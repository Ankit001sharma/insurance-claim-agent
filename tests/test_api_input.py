"""What the API accepts from the browser (audit B4: internal event kinds and unknown fields; B7: text
lengths and body size). No model calls: fake agents, as in test_api.py."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from tests.clients import for_client
from tests.test_api import CASE, _create, make_client


@pytest.fixture
def client(monkeypatch, tmp_path):
    yield from make_client(monkeypatch, tmp_path)


# ---------- B4: only real events, with known fields ----------
@pytest.mark.parametrize("kind", ["document", "check", "made_up"])
def test_internal_or_unknown_event_kinds_are_refused(client, kind):
    case_id = _create(client)
    r = client.post(f"/api/cases/{case_id}/events",
                    json={"kind": kind, "name": "insurer_reply", "text": "x", "reading": {"a": 1}})
    assert r.status_code == 422
    assert client.get(f"/api/cases/{case_id}").status_code == 200     # the case still opens
    assert "insurer_reply" not in (client.get(f"/api/cases/{case_id}").json()["lifecycle"]["letters"] or {})


def test_unknown_event_fields_are_refused(client):
    case_id = _create(client)
    r = client.post(f"/api/cases/{case_id}/events",
                    json={"kind": "complaint_sent", "on": "2025-01-21", "notes_blob": "x" * 1000})
    assert r.status_code == 422
    assert [e["kind"] for e in client.get(f"/api/cases/{case_id}").json()["lifecycle"]["events"]] == \
        ["rejection_received"]


def test_a_real_event_with_its_fields_is_recorded(client):
    case_id = _create(client)
    client.post(f"/api/cases/{case_id}/events", json={"kind": "complaint_sent", "on": "2025-01-21"})
    r = client.post(f"/api/cases/{case_id}/events",
                    json={"kind": "insurer_reply", "on": "2025-01-22", "outcome": "partly",
                          "amount_offered_inr": 30000, "ombudsman_details_given": True})
    assert r.status_code == 200 and r.json()["last_error"] == []
    assert r.json()["events"][-1] == {"kind": "insurer_reply", "on": "2025-01-22", "outcome": "partly",
                                      "amount_offered_inr": 30000, "ombudsman_details_given": True}


def test_a_refused_event_is_still_explained_not_an_error(client):
    """Rule problems (wrong order, missing outcome) stay in last_error with HTTP 200, as before."""
    case_id = _create(client)
    r = client.post(f"/api/cases/{case_id}/events", json={"kind": "insurer_reply", "on": "2025-01-21"})
    assert r.status_code == 200 and r.json()["last_error"]


# ---------- B7: text the model reads has a maximum length ----------
@pytest.mark.parametrize("field, size", [("complainant_argument", 10_001), ("insurer_argument", 10_001),
                                         ("insurer", 201), ("title", 201),
                                         ("rejection_reason_as_written", 2_001)])
def test_over_long_case_fields_are_refused(client, field, size):
    r = client.post("/api/cases", json={**for_client(client, CASE), field: "a" * size})
    assert r.status_code == 422, r.text


@pytest.mark.parametrize("field", ["diagnosis", "treatment_given"])
def test_over_long_facts_are_refused(client, field):
    r = client.post("/api/cases", json={**for_client(client, CASE), "facts": {**CASE["facts"], field: "a" * 2_001}})
    assert r.status_code == 422, r.text


def test_fields_at_their_limit_are_accepted(client):
    r = client.post("/api/cases", json={**for_client(client, CASE), "complainant_argument": "a" * 10_000, "insurer": "b" * 200})
    assert r.status_code == 201, r.text


def test_over_long_reply_and_note_are_refused(client):
    case_id = _create(client)
    assert client.post(f"/api/cases/{case_id}/reply", json={"text": "a" * 50_001}).status_code == 422
    r = client.post(f"/api/cases/{case_id}/drafts/insurer_complaint/revise", json={"note": "a" * 2_001})
    assert r.status_code == 422


def test_a_huge_request_body_is_refused_before_it_is_read(client, monkeypatch):
    from backend.api import main
    monkeypatch.setattr(main, "MAX_BODY_BYTES", 1_000)
    r = client.post("/api/cases", content=b"{" + b" " * 2_000 + b"}",
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def test_a_huge_body_without_a_length_is_refused(client, monkeypatch):
    from backend.api import main
    monkeypatch.setattr(main, "MAX_BODY_BYTES", 1_000)

    def chunks():
        for _ in range(5):
            yield b" " * 500
    r = client.post("/api/cases", content=chunks(), headers={"Content-Type": "application/json"})
    assert r.status_code == 413
