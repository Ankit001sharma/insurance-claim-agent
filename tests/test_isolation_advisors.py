"""One advisor never sees or changes another advisor's cases or clients (31 Dec, advisor accounts, sessions 2-3).

Asha has a client, and a case with a paper, a draft to approve and an overdue deadline. Ravi then calls EVERY route in the
app: it goes through app.routes, so a new route is covered without touching this file, or fails the test:
- a route with {case_id} or {client_id} must answer Ravi exactly as it does for one that does not exist (404);
- any other route must be listed below, as LISTS (checked: nothing of Asha's in it) or NO_CASE_DATA (why).
Runs on SQLite and on Postgres. Fake agents, no model calls."""
import ast
import inspect
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("langgraph")

from fastapi.routing import APIRoute

from backend import store
from backend.api.main import app
from backend.graph import lifecycle
from tests.clients import CONSENT, for_client
from tests.test_advisors import _add, _browser, _sign_in, accounts  # noqa: F401 - the fixture
from tests.test_storage import CASE, _finish_jobs, storage  # noqa: F401 - the fixture

LATER = {"X-Simulated-Today": "2025-02-10"}      # past the insurer's 14 days, so Asha has an overdue deadline
SECRET = "Zebra-Quartz"                          # typed into Asha's case only: it must never reach Ravi
MISSING = "CF-9999"
MISSING_CLIENT = "0" * 32

# Bodies for routes that need one. A new route without one answers 422, not 404, and fails the test.
BODIES = {
    ("POST", "/api/cases/{case_id}/events"): {"kind": "closed_by_user", "on": "2025-02-10"},
    ("POST", "/api/cases/{case_id}/reply"): {"text": "We regret to inform you that the claim remains rejected. " * 3},
    ("POST", "/api/cases/{case_id}/drafts/{kind}/revise"): {"note": "Make it shorter, please."},
    ("PUT", "/api/clients/{client_id}"): {"name": "Changed Name", "phone": "98765 00000"},
}
# Routes across cases: Asha's answer names her case; Ravi's must not.
LISTS = {("GET", "/api/cases"), ("GET", "/api/deadlines"), ("GET", "/api/approvals"), ("GET", "/api/reminders"),
         ("GET", "/api/clients")}
# Every other route, and why it cannot show one advisor's data to another.
NO_CASE_DATA = {
    ("GET", "/api/health"): "public: whether sign-in is needed",
    ("POST", "/api/login"): "public: signs in",
    ("POST", "/api/logout"): "public: signs out",
    ("POST", "/api/reminders/run"): "the scheduler's own token; answers nobody else",
    ("GET", "/api/sources/{chunk_id}"): "public rules and policy text",
    ("GET", "/api/rules"): "public rules and vocabulary",
    ("GET", "/api/consent"): "the consent sentence, the same for everyone",
    ("POST", "/api/clients"): "makes the caller's own client",
    ("GET", "/api/me"): "the caller's own account",
    ("POST", "/api/me/password"): "the caller's own password (test_advisors.py)",
    ("GET", "/api/advisors"): "admins only (test_only_admins_list_advisors)",
    ("POST", "/api/cases"): "makes the caller's own case (test_a_new_case_is_the_callers)",
    ("POST", "/api/documents/read"): "reads the request's own file; stores nothing",
    ("POST", "/api/documents/facts"): "reads the request's own text (test_nobody_can_use_anothers_client)",
    ("POST", "/api/reminders/test"): "emails the caller (test_reminders.py)",
}


def _api_routes(routes):
    """(method, path) of every /api route, also inside included routers (FastAPI keeps those as they are)."""
    for r in routes:
        inner = getattr(r, "original_router", None)
        if inner is not None:
            yield from _api_routes(inner.routes)
        elif isinstance(r, APIRoute):
            yield from ((m, r.path) for m in sorted(r.methods) if r.path.startswith("/api"))
        else:                                                       # the docs pages and the web app's files
            assert not r.path.startswith("/api"), f"a kind of route this test cannot check: {r!r}"


ROUTES = sorted(set(_api_routes(app.routes)))
CASE_ROUTES = [r for r in ROUTES if "{case_id}" in r[1]]
CLIENT_ROUTES = [r for r in ROUTES if "{client_id}" in r[1]]


def _call(browser, method, path, case_id, client_id=MISSING_CLIENT):
    url = path.replace("{case_id}", case_id).replace("{client_id}", client_id).replace("{kind}", "insurer_complaint").replace("{chunk_id}", "x")
    return browser.request(method, url, json=BODIES.get((method, path)), headers=LATER)


def _new_case(browser, marker) -> str:
    """A case with a paper, sent to the insurer on 21 Jan and changed after: a draft waits and a deadline runs."""
    body = {**for_client(browser, CASE, name=f"{marker} Client"), "title": f"{marker} claim", "insurer": f"{marker} Insurance",
            "documents": [{"name": f"{marker}.pdf", "kind": "other", "pages": [{"page": 1, "text": f"{marker} paper"}]}]}
    r = browser.post("/api/cases", json=body, headers=LATER)
    assert r.status_code == 201, r.text
    _finish_jobs()
    return r.json()["id"]


@pytest.fixture
def two(accounts):  # noqa: F811
    """Asha and Ravi (advisors) and an admin, each signed in; Asha and Ravi have a case each."""
    _add("admin@example.com", role="admin", name="Admin")
    people = {}
    for who in ("asha", "ravi"):
        _add(f"{who}@example.com", name=who.title())
    for who in ("asha", "ravi", "admin"):
        people[who] = _browser()
        assert _sign_in(people[who], f"{who}@example.com", ip=f"198.51.100.{len(people)}").status_code == 204
    people["asha_case"] = _new_case(people["asha"], SECRET)
    people["ravi_case"] = _new_case(people["ravi"], "Mango")
    for who in ("asha", "ravi"):
        people[f"{who}_client"] = people[who].get(f"/api/cases/{people[f'{who}_case']}").json()["client"]["id"]
    return people


def _leaks(text: str, people) -> bool:
    return SECRET in text or people["asha_case"] in text or people["asha_client"] in text


def test_every_route_is_checked_or_explained():
    known = set(CASE_ROUTES) | set(CLIENT_ROUTES) | LISTS | set(NO_CASE_DATA)
    assert set(ROUTES) - known == set(), "say in this file why these routes are safe, or check them"
    assert known - set(ROUTES) == set(), "these routes no longer exist"
    # The walk above must really find them: compare with the API's own description of itself.
    described = {(m.upper(), path) for path, methods in app.openapi()["paths"].items() for m in methods}
    assert described <= set(ROUTES) and len(CASE_ROUTES) >= 10 and len(CLIENT_ROUTES) >= 2


def test_another_advisors_case_looks_like_no_case_on_every_route(two):
    before = two["asha"].get(f"/api/cases/{two['asha_case']}", headers=LATER).json()
    wrong = {}
    for method, path in CASE_ROUTES:
        hers, none = (_call(two["ravi"], method, path, c) for c in (two["asha_case"], MISSING))
        same = hers.text.replace(two["asha_case"], MISSING) == none.text
        if (hers.status_code, none.status_code) != (404, 404) or not same or SECRET in hers.text:
            wrong[f"{method} {path}"] = (hers.status_code, none.status_code, hers.text[:120])
    assert wrong == {}
    after = two["asha"].get(f"/api/cases/{two['asha_case']}", headers=LATER).json()
    assert after == before                                          # nothing he sent changed her case


def test_the_owner_reaches_every_one_of_those_routes(two):
    """Otherwise the 404s above would prove nothing. Closing the case comes last: it ends the others."""
    last = ("POST", "/api/cases/{case_id}/events")
    for method, path in [*(r for r in CASE_ROUTES if r != last), last]:
        r = _call(two["asha"], method, path, two["asha_case"])
        expected = 409 if path.endswith("/retry") else 200          # only a failed assessment can be retried
        assert r.status_code == expected, (method, path, r.status_code, r.text[:200])


def test_another_advisors_client_looks_like_no_client_on_every_route(two):
    url = f"/api/clients/{two['asha_client']}"
    before = two["asha"].get(url).json()
    assert SECRET in before["name"] and [c["id"] for c in before["cases"]] == [two["asha_case"]]
    for method, path in CLIENT_ROUTES:
        hers, none = (_call(two["ravi"], method, path, "", c) for c in (two["asha_client"], MISSING_CLIENT))
        assert (hers.status_code, none.status_code) == (404, 404), (method, path)
        assert hers.text.replace(two["asha_client"], MISSING_CLIENT) == none.text and SECRET not in hers.text
    assert two["asha"].get(url).json() == before
    for method, path in CLIENT_ROUTES:                              # and Asha does reach each of them
        assert _call(two["asha"], method, path, "", two["asha_client"]).status_code == 200, (method, path)


def test_nobody_can_use_anothers_client(two):
    """Not in a new case, nor to read papers: not even an admin, or the case and its client would have two owners."""
    cases = len(store.list_cases(store.SYSTEM))
    papers = [{"name": "a.pdf", "kind": "other", "pages": [{"page": 1, "text": "Some text"}]}]
    for who, facts_status in (("ravi", 404), ("admin", 200)):       # an admin may see her client, so may read for her
        for client_id in (two["asha_client"], MISSING_CLIENT):
            r = two[who].post("/api/cases", json={**CASE, "client_id": client_id, "consent": CONSENT}, headers=LATER)
            assert r.status_code == 404 and SECRET not in r.text, who
        r = two[who].post("/api/documents/facts", json={"client_id": two["asha_client"], "consent": CONSENT,
                                                        "documents": papers})
        assert r.status_code == facts_status and SECRET not in r.text
    assert len(store.list_cases(store.SYSTEM)) == cases


def test_lists_show_only_your_own_cases(two):
    for who in ("asha", "ravi"):
        two[who].post(f"/api/cases/{two[f'{who}_case']}/events", json={"kind": "complaint_sent", "on": "2025-01-21"},
                      headers=LATER)
    approvals = [_call(two[w], "GET", "/api/approvals", "") for w in ("asha", "ravi")]
    for method, path in sorted(LISTS):
        ravi = _call(two["ravi"], method, path, "")
        assert ravi.status_code == 200 and not _leaks(ravi.text, two), (path, ravi.text[:200])
        if path != "/api/approvals":                                # nothing to approve once it is sent
            what = "client" if path == "/api/clients" else "case"
            assert two[f"ravi_{what}"] in ravi.text, path
            assert two[f"asha_{what}"] in _call(two["asha"], method, path, "").text, path
    assert all(r.status_code == 200 for r in approvals)


def test_approvals_show_only_your_own_drafts(two):
    rows = {w: [r["case_id"] for r in _call(two[w], "GET", "/api/approvals", "").json()] for w in ("asha", "ravi")}
    assert rows == {"asha": [two["asha_case"]], "ravi": [two["ravi_case"]]}


def test_admin_sees_both_cases(two):
    both = {two["asha_case"], two["ravi_case"]}
    clients = two["admin"].get("/api/clients").json()
    assert {c["id"] for c in clients} == {two["asha_client"], two["ravi_client"]} and not any(c["mine"] for c in clients)
    assert {c["id"] for c in two["admin"].get("/api/cases").json()} == both
    assert {r["case_id"] for r in two["admin"].get("/api/approvals", headers=LATER).json()} == both
    for case_id in both:
        assert two["admin"].get(f"/api/cases/{case_id}").status_code == 200
        assert two["admin"].get(f"/api/cases/{case_id}/drafts/insurer_complaint").status_code == 200


def test_a_new_case_is_the_callers(two):
    asha = store.find_advisor("asha@example.com")
    case = store.get_case(asha["id"], two["asha_case"])
    assert case["owner_advisor_id"] == asha["id"]
    assert store.get_case(store.find_advisor("ravi@example.com")["id"], two["asha_case"]) is None


def test_only_admins_list_advisors(two):
    for who in ("asha", "ravi"):
        r = two[who].get("/api/advisors")
        assert r.status_code == 403 and "example.com" not in r.text
    r = two["admin"].get("/api/advisors")
    assert [a["email"] for a in r.json()] == sorted(a["email"] for a in r.json())
    assert {(a["email"], a["active"]) for a in r.json()} == {
        ("admin@example.com", True), ("asha@example.com", True), ("ravi@example.com", True)}
    assert "scrypt" not in r.text and "session_version" not in r.text


def test_a_disabled_advisor_gets_401_everywhere(two):
    store.disable_advisor(store.find_advisor("asha@example.com")["id"])
    open_to_all = {p for (_, p), why in NO_CASE_DATA.items() if why.startswith("public: ")} | {"/api/reminders/run"}
    for method, path in ROUTES:
        if path not in open_to_all:
            assert _call(two["asha"], method, path, two["asha_case"], two["asha_client"]).status_code == 401, (method, path)
    assert two["admin"].get(f"/api/cases/{two['asha_case']}").status_code == 200      # her cases are kept


def test_a_live_stream_ends_when_its_advisor_is_disabled(two):
    """The sign-in check happens once, when the stream opens: the steps themselves must stop too."""
    asha = store.find_advisor("asha@example.com")
    store.set_job(store.SYSTEM, two["asha_case"], "running")                           # so it would go on for ever
    from backend.api.routes import cases
    events = cases.live_steps(asha["id"], two["asha_case"], 0)
    assert "event: step" in next(events)
    store.disable_advisor(asha["id"])
    assert all("event: step" in e for e in events)                  # ends, instead of going on for ever


# ---------- the store and the lifecycle check it themselves, so a route cannot forget ----------
START_UP_ONLY = {"fail_unfinished", "give_unowned_cases_to"}
ACCOUNTS = {"clean_email", "create_advisor", "first_admin", "create_first_admin", "get_advisor", "find_advisor",
            "password_hash_of", "list_advisors", "disable_advisor", "enable_advisor", "update_advisor", "change_password",
            "set_password", "record_login"}


def test_every_store_function_about_cases_asks_who_is_asking():
    for name, fn in inspect.getmembers(store, inspect.isfunction):
        if fn.__module__ != store.__name__ or name.startswith("_") or name in ACCOUNTS | START_UP_ONLY:
            continue
        first = next(iter(inspect.signature(fn).parameters.values()))
        assert first.name == "advisor_id" and first.default is inspect.Parameter.empty, name


def test_the_store_refuses_reads_and_writes_on_anothers_case(two):
    ravi, case_id = store.find_advisor("ravi@example.com")["id"], two["asha_case"]
    assert store.get_case(ravi, case_id) is None and case_id not in {c["id"] for c in store.list_cases(ravi)}
    assert store.get_progress(ravi, case_id) == [] and store.get_uploads(ravi, case_id)["documents"] == []
    before = store.get_case(store.SYSTEM, case_id), store.get_progress(store.SYSTEM, case_id)
    for write in (lambda: store.set_job(ravi, case_id, "failed"), lambda: store.save_assessment(ravi, case_id, {}),
                  lambda: store.add_progress(ravi, case_id, "judge", "x"), lambda: store.clear_progress(ravi, case_id)):
        with pytest.raises(store.NoSuchCase):
            write()
    client_id = two["asha_client"]
    assert store.client_of_case(ravi, case_id) is None and client_id not in {c["id"] for c in store.list_clients(ravi)}
    assert store.list_cases(ravi, client_id) == []
    for use in (lambda: store.require_client(ravi, client_id), lambda: store.update_client(ravi, client_id, "x", None, None)):
        with pytest.raises(store.NoSuchClient):
            use()
    assert (store.get_case(store.SYSTEM, case_id), store.get_progress(store.SYSTEM, case_id)) == before


@pytest.mark.parametrize("nobody", [None, "", 0, "someone-else", "%", "' OR 1=1 --"])
def test_a_missing_or_made_up_advisor_sees_nothing(two, nobody):
    if isinstance(nobody, str) and nobody:
        assert store.list_cases(nobody) == [] and store.get_case(nobody, two["asha_case"]) is None
        assert store.list_clients(nobody) == []
    else:
        with pytest.raises(TypeError):                              # a forgotten advisor is a bug, not "everyone"
            store.list_cases(nobody)
        with pytest.raises(TypeError):
            store.list_clients(nobody)


def test_the_lifecycle_gate_refuses_anothers_case(two):
    from backend.api import owned_lifecycle as owned
    ravi, case_id = store.find_advisor("ravi@example.com")["id"], two["asha_case"]
    before = lifecycle.status(case_id)
    for call in (lambda: owned.status(ravi, case_id), lambda: owned.check(ravi, case_id),
                 lambda: owned.record_event(ravi, case_id, {"kind": "closed_by_user", "on": "2025-02-10"}),
                 lambda: owned.propose_reply(ravi, case_id, "x" * 80),
                 lambda: owned.approve_draft(ravi, case_id, "insurer_complaint"),
                 lambda: owned.request_revision(ravi, case_id, "insurer_complaint", "note")):
        with pytest.raises(store.NoSuchCase):
            call()
    assert lifecycle.status(case_id) == before


def test_routes_cannot_go_round_the_checks():
    """In backend/api only the gate, the background worker and start-up may call the lifecycle itself, and no
    route may act as the system (which sees every case)."""
    api = Path(lifecycle.__file__).resolve().parents[1] / "api"
    may_call_lifecycle = {"owned_lifecycle.py", "jobs.py", "main.py"}
    for path in api.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == "lifecycle":
                assert path.name in may_call_lifecycle, f"{path.name}:{node.lineno} calls lifecycle.{node.func.attr}"
            if isinstance(node, ast.Attribute) and node.attr == "SYSTEM":
                assert path.name == "jobs.py", f"{path.name}:{node.lineno} acts as the system"
