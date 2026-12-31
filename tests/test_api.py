"""The HTTP API with fake agents (AGENTS_FAKE=1), a temporary SQLite store and an in-memory lifecycle.
No model calls: backend.core.llm.completion is replaced by a function that fails the test."""
import json

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from backend import store
from backend.agents import fake
from backend.api import jobs
from backend.api.main import app
from backend.api.routes import cases as case_routes
from backend.graph import lifecycle
from tests.clients import for_client

TODAY = {"X-Simulated-Today": "2025-01-22"}
CASE = {
    "insurer": "Star Health",
    "rejection_reason_as_written": "Hospitalisation not justified; treatment could be done as OPD",
    "rejection_date": "2025-01-20",
    "facts": {"admission": "2025-01-03", "discharge": "2025-01-05", "diagnosis": "Acute gastroenteritis",
              "treatment_given": "IV fluids, IV antibiotics", "doctor_advised_admission": True,
              "amount_claimed_inr": 48500},
    "insurer_argument": "Oral medicines would have been enough.",
    "complainant_argument": "The doctor admitted me because I could not keep fluids down.",
}


@pytest.fixture
def client(monkeypatch, tmp_path):
    yield from make_client(monkeypatch, tmp_path)


def make_client(monkeypatch, tmp_path):
    """The API with fake agents and a temporary store (other test files build their `client` fixture with it)."""
    monkeypatch.setenv("AGENTS_FAKE", "1")
    monkeypatch.setenv("ALLOW_SIMULATED_TODAY", "1")
    monkeypatch.setenv("TRACING", "off")
    monkeypatch.setenv("ALLOW_NO_PASSWORD", "1")       # sign-in has its own tests (test_auth.py, test_advisors.py)
    monkeypatch.delenv("K_SERVICE", raising=False)
    monkeypatch.setattr("backend.core.llm.completion",
                        lambda *a, **k: pytest.fail("the API called a real model"))
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "app.sqlite")
    monkeypatch.setattr(jobs, "FAKE_STEP_SECONDS", 0)
    monkeypatch.setattr(case_routes, "POLL_SECONDS", 0.01)
    agents = fake.fake_agents()
    agents.pop("read_fn")
    lifecycle.use(lifecycle.build(**agents, checkpointer=InMemorySaver()))
    yield TestClient(app, headers=TODAY)
    lifecycle.use(None)


def _events(client, case_id: str, **params) -> list[tuple[str, dict]]:
    """Read the stream to its end: [(event, data), ...]."""
    out, event = [], None
    with client.stream("GET", f"/api/cases/{case_id}/stream", params=params) as r:
        assert r.headers["content-type"].startswith("text/event-stream")
        for line in r.iter_lines():
            if line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: "):
                out.append((event, json.loads(line[6:])))
    return out


def _create(client, body=None) -> str:
    r = client.post("/api/cases", json=for_client(client, body or CASE))
    assert r.status_code == 201, r.text
    case_id = r.json()["id"]
    assert _events(client, case_id)[-1][0] == "done"
    return case_id


def test_health_shows_fake_agents_and_simulated_date(client):
    body = client.get("/api/health").json()
    assert {k: body[k] for k in ("ok", "fake_agents", "today", "simulated_today_allowed")} == \
        {"ok": True, "fake_agents": True, "today": "2025-01-22", "simulated_today_allowed": True}
    assert body["password_required"] is False and body["signed_in"] is True and body["model_strong"]


def test_create_stream_done_then_case_shows_decision_and_stage(client):
    r = client.post("/api/cases", json=for_client(client, CASE))
    assert r.status_code == 201 and r.json()["id"] == "CF-0001"
    events = _events(client, "CF-0001")
    steps = [d for e, d in events if e == "step"]
    assert [s["seq"] for s in steps] == list(range(1, len(steps) + 1))
    assert {"intake", "judge", "verify"} <= {s["agent"] for s in steps}
    assert events[-1] == ("done", {"job_status": "done", "error": None})

    case = client.get("/api/cases/CF-0001").json()
    assert case["job_status"] == "done" and case["assessment"]["decision"] == "contest"
    assert case["case_input"]["id"] == "CF-0001" and case["rejection_date"] == "2025-01-20"
    assert case["case_text"].startswith("Insurer: Star Health") and case["trace_url"] is None
    for ground in case["assessment"]["grounds"]:        # case quotes are found in the text the UI shows
        assert ground["citation"]["quote"] in case["case_text"]
    assert case["stay"]["met_24h"] is True and "2 calendar days" in case["stay"]["text"]   # by backend/rules
    life = case["lifecycle"]
    assert life["stage"] == "rejected" and life["waiting"]
    assert life["events"] == [{"kind": "rejection_received", "on": "2025-01-20"}]
    assert life["drafts"]["insurer_complaint"]["status"] == "draft"
    assert life["advice"]["recommendation"]["action"]

    listed = client.get("/api/cases").json()
    assert listed[0]["id"] == "CF-0001" and listed[0]["decision"] == "contest"
    assert listed[0]["stage"] == "rejected" and listed[0]["approvals_pending"] == 1
    assert listed[0]["title"] == "Star Health: Acute gastroenteritis"
    assert listed[0]["rejection_reason"] == CASE["rejection_reason_as_written"]


def test_stream_resumes_after_last_seen_step(client):
    case_id = _create(client)
    all_steps = [d for e, d in _events(client, case_id) if e == "step"]
    assert client.get(f"/api/cases/{case_id}/progress").json() == all_steps
    later = _events(client, case_id, after=all_steps[-2]["seq"])
    assert [d["seq"] for e, d in later if e == "step"] == [all_steps[-1]["seq"]]
    with client.stream("GET", f"/api/cases/{case_id}/stream",
                       headers={"Last-Event-ID": str(all_steps[-1]["seq"])}) as r:
        assert "event: step" not in "".join(r.iter_text())


@pytest.mark.parametrize("change", [
    {"facts": {**CASE["facts"], "admission": "2025-01-06"}},          # admission after discharge
    {"facts": {**CASE["facts"], "amount_claimed_inr": -5}},
    {"facts": {**CASE["facts"], "discharge": "05/01/2025"}},          # not ISO
    {"complainant_argument": ""},
    {"rejection_date": "2025-01-01"},                                  # before admission
    {"rejection_date": "2025-02-01"},                                  # after (simulated) today
    {"surprise": "field"},
])
def test_invalid_case_is_422(client, change):
    assert client.post("/api/cases", json={**for_client(client, CASE), **change}).status_code == 422


def test_unknown_case_is_404(client):
    assert client.get("/api/cases/CF-9999").status_code == 404
    assert client.post("/api/cases/CF-9999/events", json={"kind": "check"}).status_code == 404
    assert client.get("/api/cases/CF-9999/stream").status_code == 404
    assert client.get("/api/sources/no-such:p1:c1").status_code == 404


def test_refused_event_comes_back_in_last_error(client):
    case_id = _create(client)
    r = client.post(f"/api/cases/{case_id}/events",
                    json={"kind": "insurer_reply", "on": "2025-01-21", "outcome": "rejected"})
    assert r.status_code == 200
    assert any("complaint_sent" in p for p in r.json()["last_error"])
    assert client.post(f"/api/cases/{case_id}/events", json={"kind": "complaint_sent"}).json()["stage"] \
        == "complaint_with_insurer"                                  # "on" defaults to (simulated) today


def test_actions_on_a_case_being_assessed_or_closed_are_409(client, monkeypatch):
    real = jobs.submit_assessment
    monkeypatch.setattr(jobs, "submit_assessment", lambda advisor_id, case_id: None)     # stays queued
    queued = client.post("/api/cases", json=for_client(client, CASE)).json()["id"]
    assert client.post(f"/api/cases/{queued}/events", json={"kind": "complaint_sent"}).status_code == 409
    assert client.post(f"/api/cases/{queued}/retry").status_code == 409
    monkeypatch.setattr(jobs, "submit_assessment", real)
    case_id = _create(client)
    assert client.post(f"/api/cases/{case_id}/events", json={"kind": "closed_by_user"}).json()["stage"] \
        == "closed_by_user"
    assert client.post(f"/api/cases/{case_id}/check").status_code == 409


def test_failed_assessment_can_be_retried(client, monkeypatch):
    real, broken = fake.canned_assessment, [True]

    def flaky(case_input, decision="contest"):
        if broken[0]:
            raise RuntimeError("model unavailable")
        return real(case_input, decision)
    monkeypatch.setattr(fake, "canned_assessment", flaky)
    case_id = client.post("/api/cases", json=for_client(client, CASE)).json()["id"]
    # plain words on screen (audit B11); the exception's own text goes to the server log
    assert _events(client, case_id)[-1] == ("failed", {"job_status": "failed", "error": (
        "The assessment failed (RuntimeError). Retry; if it fails again, the server log has the details.")})
    assert client.get(f"/api/cases/{case_id}").json()["lifecycle"] is None
    broken[0] = False
    assert client.post(f"/api/cases/{case_id}/retry").status_code == 200
    events = _events(client, case_id)
    assert events[-1][0] == "done" and events[0][1]["seq"] == 1         # old steps cleared


def test_sources_returns_the_chunk_text(client):
    chunk_id, words = fake.POLICY_24H
    r = client.get(f"/api/sources/{chunk_id}")
    if r.status_code == 404:
        pytest.skip("document index not built")
    body = r.json()
    assert words in body["text"] and body["page"] == 4 and body["file"].endswith(".pdf")


def test_approvals_list_drafts_until_approved(client):
    case_id = _create(client)
    rows = client.get("/api/approvals").json()
    assert rows == [{"case_id": case_id, "case_title": "Star Health: Acute gastroenteritis",
                     "kind": "insurer_complaint", "version": 1, "subject": rows[0]["subject"],
                     "for_action": "send_complaint_to_insurer", "drafted_on": "2025-01-22"}]
    draft = client.get(f"/api/cases/{case_id}/drafts/insurer_complaint").json()
    assert "Rs 48,500" in draft["text"]
    assert client.get(f"/api/cases/{case_id}/drafts/ombudsman_complaint").status_code == 404
    assert client.get(f"/api/cases/{case_id}/drafts/letter").status_code == 422

    revised = client.post(f"/api/cases/{case_id}/drafts/insurer_complaint/revise", json={"note": "Shorter."})
    assert revised.json()["drafts"]["insurer_complaint"]["version"] == 2
    approved = client.post(f"/api/cases/{case_id}/drafts/insurer_complaint/approve").json()
    assert approved["drafts"]["insurer_complaint"]["status"] == "approved"
    assert client.get("/api/approvals").json() == []
    again = client.post(f"/api/cases/{case_id}/drafts/insurer_complaint/approve").json()
    assert again["last_error"]                                          # already approved


def test_deadlines_across_cases_soonest_first(client):
    first, second = _create(client), _create(client)
    client.post(f"/api/cases/{second}/events", json={"kind": "complaint_sent", "on": "2025-01-21"})
    client.post(f"/api/cases/{first}/events", json={"kind": "complaint_sent", "on": "2025-01-22"})
    rows = client.get("/api/deadlines", headers={"X-Simulated-Today": "2025-02-04"}).json()
    replies = [r for r in rows if r["id"] == "insurer_reply"]
    assert [r["case_id"] for r in replies] == [second, first]
    assert [r["due"] for r in rows] == sorted(r["due"] for r in rows)
    assert replies[0]["days_left"] == 0 and replies[1]["days_left"] == 1   # counted from the request's date
    late = client.get("/api/deadlines", headers={"X-Simulated-Today": "2025-02-10"}).json()
    assert late[0]["status"] == "overdue" and late[0]["days_late"] == 6
    summary = {c["id"]: c for c in client.get("/api/cases").json()}
    assert summary[second]["next_deadline"]["id"] == "insurer_reply"
    detail = client.get(f"/api/cases/{second}", headers={"X-Simulated-Today": "2025-02-10"}).json()
    assert detail["next_deadline"]["days_late"] == 6
    assert detail["lifecycle"]["deadlines"][0]["rule"] == "insurer_resolve_14_days"


def test_reply_is_read_but_not_recorded(client):
    case_id = _create(client)
    client.post(f"/api/cases/{case_id}/events", json={"kind": "complaint_sent", "on": "2025-01-21"})
    letter = ("Dated 05/02/2025. We regret we are unable to reconsider your claim, as the treatment could be "
              "done as OPD. If not satisfied you may approach the Insurance Ombudsman.")
    reading = client.post(f"/api/cases/{case_id}/reply", json={"text": letter},
                          headers={"X-Simulated-Today": "2025-02-06"}).json()
    assert reading["proposed_event"] == {"kind": "insurer_reply", "on": "2025-02-05", "outcome": "rejected",
                                         "ombudsman_details_given": True, "amount_offered_inr": None}
    life = client.get(f"/api/cases/{case_id}").json()["lifecycle"]
    assert [e["kind"] for e in life["events"]] == ["rejection_received", "complaint_sent"]
    assert life["documents"] == ["insurer_reply"] and life["letters"]["insurer_reply"] == letter
    for reason in reading["reasons"]:                     # reasons quote the letter the UI can show
        assert reason["citation"]["quote"] in life["letters"]["insurer_reply"]


def test_simulated_date_header_ignored_unless_allowed(client, monkeypatch):
    monkeypatch.delenv("ALLOW_SIMULATED_TODAY")
    assert client.get("/api/health").json()["today"] != "2025-01-22"


def test_rules_lists_deadline_rules_and_vocabulary(client):
    body = client.get("/api/rules").json()
    assert "insurer_resolve_14_days" in body["deadline_rules"]
    assert body["event_kinds"]["insurer_reply"]["outcomes"] == ["resolved", "partly", "rejected"]
    assert "active_treatment_given" in body["patient_grounds"]
    assert "active_treatment" in body["medical_points"]


def test_docs_list_every_route(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/api/health", "/api/cases", "/api/cases/{case_id}", "/api/cases/{case_id}/stream",
              "/api/cases/{case_id}/retry", "/api/cases/{case_id}/events", "/api/cases/{case_id}/check",
              "/api/cases/{case_id}/reply", "/api/cases/{case_id}/drafts/{kind}",
              "/api/cases/{case_id}/drafts/{kind}/approve", "/api/cases/{case_id}/drafts/{kind}/revise",
              "/api/sources/{chunk_id}", "/api/rules", "/api/deadlines", "/api/approvals", "/api/login", "/api/logout",
              "/api/me"):
        assert p in paths, p


def test_assessment_schema_accepts_older_answers():
    from backend.api.schemas import Assessment
    old = Assessment.model_validate({"decision": "contest", "rules": ["policy_24_hour_condition"],
                                     "grounds": [{"ground": "emergency_admission", "citation": {"source": "case"}}]})
    assert old.rules[0].rule == "policy_24_hour_condition" and old.grounds[0].citation.quote == ""


def test_whole_case_from_rejection_to_paid(client):
    """The Day 24 browser flow, through the API: every step the UI takes, all on fake agents."""
    case_id = _create(client)
    url = f"/api/cases/{case_id}"
    on = {"X-Simulated-Today": "2025-02-20"}
    assert client.post(f"{url}/drafts/insurer_complaint/approve").json()["drafts"]["insurer_complaint"]["status"] \
        == "approved"
    assert client.post(f"{url}/events", json={"kind": "complaint_sent", "on": "2025-01-22"}).json()["last_error"] == []
    letter = ("Dated 05/02/2025. We regret we are unable to reconsider your claim, as the treatment could be "
              "done as OPD. You may approach the Insurance Ombudsman, whose address is enclosed.")
    reading = client.post(f"{url}/reply", json={"text": letter}, headers=on).json()
    life = client.post(f"{url}/events", json=reading["proposed_event"], headers=on).json()
    assert life["stage"] == "insurer_replied" and life["last_error"] == []
    assert life["drafts"]["ombudsman_complaint"]["status"] == "draft"
    assert any(a["action"] == "approve_draft" and a["draft"] == "ombudsman_complaint" for a in life["actions"])
    client.post(f"{url}/drafts/ombudsman_complaint/approve", headers=on)
    for event in ({"kind": "ombudsman_filed", "on": "2025-02-10"},
                  {"kind": "award_received", "on": "2025-02-15", "outcome": "allowed"},
                  {"kind": "award_complied", "on": "2025-02-18"}):
        life = client.post(f"{url}/events", json=event, headers=on).json()
        assert life["last_error"] == [], life["last_error"]
    assert life["stage"] == "closed_paid" and not life["waiting"] and life["actions"] == []
    assert client.post(f"{url}/check").status_code == 409
    assert client.get("/api/cases").json()[0]["stage"] == "closed_paid"
