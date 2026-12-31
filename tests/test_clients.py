"""Clients and their consent (31 Dec, advisor accounts, session 3). Who may see whose clients is in
test_isolation_advisors.py. Runs on SQLite and on Postgres. No model calls: where a test needs to see what the
model would receive, backend.core.llm.completion is replaced and the messages are kept."""
import functools
import json
from types import SimpleNamespace as NS

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from backend import store
from backend.agents import fake, reply_reader
from backend.api.main import app
from backend.core import consent, llm, privacy
from backend.graph import lifecycle, team
from tests.clients import CONSENT, for_client
from tests.test_advisors import _add, _browser, _sign_in, accounts  # noqa: F401 - the fixture
from tests.test_storage import CASE, _finish_jobs, _stop, storage  # noqa: F401 - the fixture

PAPERS = [{"name": "a.pdf", "kind": "other", "pages": [{"page": 1, "text": "Meena could not keep fluids down."}]}]


@pytest.fixture
def client(storage):  # noqa: F811
    return TestClient(app, headers={"X-Simulated-Today": "2025-01-22"})


def _create(client, body) -> dict:
    r = client.post("/api/cases", json=body)
    assert r.status_code == 201, r.text
    _finish_jobs()
    return client.get(f"/api/cases/{r.json()['id']}").json()


# ---------- consent ----------

def test_the_sentence_is_the_one_the_owner_approved():
    """Cases carry it, so an old version is never edited: add a new one."""
    assert consent.VERSIONS["1"]["sentence"] == \
        "My client has agreed to share these papers with Claim Fighter for this complaint."


@pytest.mark.parametrize("ticked", [None, {}, {"agreed": False, "version": "1"}, {"version": "1"}, {"agreed": True},
                                    {"agreed": True, "version": "0"}, {"agreed": True, "version": ""}])
def test_nothing_happens_without_consent(client, ticked):
    body = {k: v for k, v in for_client(client, CASE).items() if k != "consent"}
    body |= {} if ticked is None else {"consent": ticked}
    assert client.post("/api/cases", json=body).status_code == 422
    assert store.list_cases("local") == []
    facts = {k: v for k, v in body.items() if k in ("client_id", "consent")} | {"documents": PAPERS}
    assert client.post("/api/documents/facts", json=facts).status_code == 422
    # and the same case is accepted once it is ticked, so the refusals above are about consent
    assert _create(client, {**body, "consent": CONSENT})["job_status"] == "done"


def test_a_paper_is_not_read_without_consent(client, monkeypatch):
    monkeypatch.setattr("backend.api.routes.documents.read_file", lambda data: pytest.fail("read without consent"))
    for query in ("", "?consent_version=", "?consent_version=0"):
        r = client.post(f"/api/documents/read{query}", content=b"%PDF-")
        assert r.status_code == 422 and "consent" in r.json()["detail"]


def test_the_case_keeps_who_ticked_what_and_when(accounts, monkeypatch):  # noqa: F811
    asha = _add("asha@example.com", name="Asha Rao")
    browser = _browser()
    assert _sign_in(browser, "asha@example.com").status_code == 204
    sentence = browser.get("/api/consent").json()
    first = _create(browser, for_client(browser, CASE))
    kept = first["consent"]
    assert (kept["advisor_id"], kept["advisor_name"]) == (asha["id"], "Asha Rao")
    assert (kept["version"], kept["sentence"]) == (sentence["version"], sentence["sentence"])
    assert kept["at"][:10] >= "2026" and kept["at"].endswith("+00:00")            # the real time, in UTC

    # New wording: the old case keeps its own, and a page still showing the old words is refused.
    monkeypatch.setitem(consent.VERSIONS, "2", {"effective_date": "2027-02-01", "sentence": "New words."})
    monkeypatch.setattr(consent, "CURRENT", "2")
    assert browser.get(f"/api/cases/{first['id']}").json()["consent"] == kept
    r = browser.post("/api/cases", json=for_client(browser, CASE))                # CONSENT is version 1
    assert r.status_code == 422 and "changed" in r.json()["detail"]
    second = _create(browser, {**for_client(browser, CASE), "consent": {"agreed": True, "version": "2"}})
    assert (second["consent"]["version"], second["consent"]["sentence"]) == ("2", "New words.")


def test_the_store_itself_refuses_a_case_without_a_client_or_consent(storage):  # noqa: F811
    mine, good = store.create_client("local", "Meena Iyer"), consent.record({"id": "local", "name": "L"}, "1")
    for bad in (None, {}, {**good, "sentence": ""}, {**good, "advisor_id": "someone else"}):
        with pytest.raises(ValueError):
            store.create_case("local", "t", CASE, client_id=mine, consent=bad)
    for nobody in (None, "", "0" * 32):
        with pytest.raises(store.NoSuchClient):
            store.create_case("local", "t", CASE, client_id=nobody, consent=good)
    assert store.list_cases("local") == []


# ---------- clients ----------

def test_a_client_is_kept_edited_and_shown_with_their_cases(client):
    r = client.post("/api/clients", json={"name": "  Meena   Iyer ", "phone": " +91 98765-43210 ", "email": "Meena@Example.com"})
    assert r.status_code == 201
    meena = r.json()
    assert (meena["name"], meena["phone"], meena["email"]) == ("Meena Iyer", "+91 98765-43210", "meena@example.com")
    assert meena["case_count"] == 0 and meena["mine"] is True
    other = client.post("/api/clients", json={"name": "arun Das"}).json()
    case = _create(client, {**CASE, "client_id": meena["id"], "consent": CONSENT})
    assert case["client"] == {"id": meena["id"], "name": "Meena Iyer"}
    assert "Meena" not in json.dumps(case["case_input"]) and "Meena" not in case["case_text"]   # not what the agents read
    _stop()
    assert [(c["name"], c["case_count"]) for c in client.get("/api/clients").json()] == [("arun Das", 0), ("Meena Iyer", 1)]

    url = f"/api/clients/{meena['id']}"
    assert client.put(url, json={"name": "Meena R. Iyer", "phone": ""}).json()["email"] is None
    shown = client.get(url).json()
    assert (shown["name"], shown["phone"]) == ("Meena R. Iyer", None) and [c["id"] for c in shown["cases"]] == [case["id"]]
    assert client.get("/api/cases").json()[0]["client"]["name"] == "Meena R. Iyer"
    assert client.get(f"/api/clients/{other['id']}").json()["cases"] == []


@pytest.mark.parametrize("bad", [{"name": "  "}, {}, {"name": "x" * 201}, {"name": 'Meena "Mini" Iyer'}, {"name": "a\\b"},
                                 {"name": "Meena", "phone": "call me"}, {"name": "Meena", "phone": "12"},
                                 {"name": "Meena", "phone": "9" * 16}, {"name": "Meena", "email": "nope"},
                                 {"name": "Meena", "owner_advisor_id": "x"}])
def test_bad_client_details_are_refused(client, bad):
    assert client.post("/api/clients", json=bad).status_code == 422
    assert client.get("/api/clients").json() == []


def test_a_case_from_before_clients_still_works(client):
    case_id = _create(client, for_client(client, CASE))["id"]
    with store._open() as run:
        run("UPDATE cases SET client_id = NULL, consent = NULL WHERE id = ?", (case_id,))
    case = client.get(f"/api/cases/{case_id}").json()
    assert case["client"] is None and case["consent"] is None
    assert client.get("/api/cases").json()[0]["client"] is None
    assert client.post(f"/api/cases/{case_id}/drafts/insurer_complaint/approve").status_code == 200


# ---------- the client's details never reach the model ----------
MEENA = {"name": "Meena Iyer", "phone": "98765 43210", "email": "meena.iyer@example.com"}
TYPED = ("Meena rang from 9876543210 (home: +91-98765-43210, Mob9876543210). MEENA IYER could not keep fluids down. "
         "Write to Meena.Iyer@Example.com.")
SECRETS = ["meena", "iyer", "98765", "43210"]


def _assert_hidden(sent: list):
    text = json.dumps(sent).lower()
    assert "fluids" in text                                         # the text did go, without her details
    assert [s for s in SECRETS if s in text] == [], text[:2000]


@pytest.fixture
def real_agents(client, monkeypatch):
    """The API on the real team, document reader and model code, with every message kept instead of sent."""
    sent = []

    def completion(model, messages, tools=None, **kw):
        sent.append(json.loads(json.dumps(messages)))
        empty = {"findings": [], "passages": [], "points": [], "answers": [], "concede": [], "checks": [], "facts": []}
        call = NS(id="1", type="function", function=NS(name=tools[-1]["function"]["name"], arguments=json.dumps(empty))) \
            if tools else None
        message = NS(content="ok", tool_calls=[call] if call else None, role="assistant")
        message.model_dump = lambda **k: {"role": "assistant", "content": "ok"}
        return NS(choices=[NS(message=message)], usage=None)
    monkeypatch.setattr(llm, "completion", completion)
    monkeypatch.setattr(llm, "MIN_INTERVAL", 0)                      # the free tier's pause between real calls

    def ask(kind):
        def agent(*args, **kwargs):
            llm.chat([{"role": "user", "content": f"{kind}: {TYPED}"}])
            made = fake.fake_agents()
            if kind == "reply":
                return {"outcome": "rejected", "proposed_event": {"kind": "insurer_reply", "on": "2025-01-22",
                                                                  "outcome": "rejected"}}
            return made[{"draft": "draft_fn", "advise": "advise_fn"}[kind]](*args, **kwargs)
        return agent
    lifecycle.use(lifecycle.build(**{**{k: v for k, v in fake.fake_agents().items() if k != "read_fn"},
                                     "draft_fn": ask("draft"), "advise_fn": ask("advise")}, checkpointer=InMemorySaver()))
    monkeypatch.setattr(reply_reader, "read_reply", ask("reply"))
    monkeypatch.setattr(team, "run_streaming", functools.partial(
        team.run_streaming, decide_fn=lambda ci: {**fake.canned_assessment(ci), "cost_usd": 0.0}, search_fn=lambda *a, **k: []))
    monkeypatch.setenv("AGENTS_FAKE", "0")
    return client, sent


def test_the_clients_details_never_reach_the_model(real_agents):
    client, sent = real_agents
    body = for_client(client, {**CASE, "complainant_argument": TYPED}, **MEENA)
    papers = [{"name": "a.pdf", "kind": "other", "pages": [{"page": 1, "text": TYPED}]}]
    r = client.post("/api/documents/facts", json={k: body[k] for k in ("client_id", "consent")} | {"documents": papers})
    assert r.status_code == 200, r.text
    _assert_hidden(sent)

    sent.clear()
    case = _create(client, body)
    assert case["job_status"] == "done", case["job_error"]
    assert len(sent) > 4 and "draft: " in json.dumps(sent)          # the team, then the first letter
    _assert_hidden(sent)

    steps = {"revise": lambda: client.post(f"/api/cases/{case['id']}/drafts/insurer_complaint/revise", json={"note": TYPED}),
             "approve": lambda: client.post(f"/api/cases/{case['id']}/drafts/insurer_complaint/approve"),
             "event": lambda: client.post(f"/api/cases/{case['id']}/events", json={"kind": "complaint_sent", "on": "2025-01-21"}),
             "check": lambda: client.post(f"/api/cases/{case['id']}/check"),
             "reply": lambda: client.post(f"/api/cases/{case['id']}/reply", json={"text": TYPED})}
    asked = {}
    for name, step in steps.items():
        sent.clear()
        r = step()
        assert r.status_code == 200, (name, r.text)
        asked[name] = len(sent)
        if sent:
            _assert_hidden(sent)
    assert asked["revise"] and asked["reply"] and asked["event"], asked


def test_changed_details_are_hidden_from_the_next_call_on(real_agents):
    client, sent = real_agents
    body = for_client(client, {**CASE, "complainant_argument": TYPED}, name="Someone Else")
    case = _create(client, body)
    assert "Meena" in json.dumps(sent)                              # not known yet: nothing marks it as a name
    assert client.put(f"/api/clients/{body['client_id']}", json=MEENA).status_code == 200
    sent.clear()
    client.post(f"/api/cases/{case['id']}/drafts/insurer_complaint/revise", json={"note": "Shorter, please."})
    _assert_hidden(sent)


@pytest.mark.parametrize("stored", ["98765 43210", "+91 98765-43210", "09876543210", "(+91) 9876 543 210"])
@pytest.mark.parametrize("written", ["9876543210", "98765 43210", "98-765-432-10", "+91 9876543210", "0091 98765 43210",
                                     "09876543210", "Mob9876543210", "(987) 654.3210"])
def test_a_phone_is_hidden_however_it_is_written(stored, written):
    messages = [{"role": "user", "content": f"Call {written}, bill 98765 rupees, ref 98765432101"}]
    with privacy.hide_client({"name": "Meena Iyer", "phone": stored, "email": None}):
        hidden, key = privacy.mask_messages(messages)
    text = hidden[0]["content"]
    assert "[PHONE_1]" in text and "bill 98765 rupees, ref 98765432101" in text      # other numbers stay
    assert key.show(text) == messages[0]["content"]
    assert privacy.mask_messages([{"role": "user", "content": "(987) 654.3210"}])[0][0]["content"] == "(987) 654.3210"
