"""For tests that need a case: every case has a client and the client's consent."""
from backend import store
from backend.core import consent

CONSENT = {"agreed": True, "version": consent.CURRENT}


def for_client(browser, body: dict, **details) -> dict:
    """`body` for POST /api/cases (or /api/documents/facts), with a new client of this browser's advisor."""
    r = browser.post("/api/clients", json={"name": "Meena Iyer", **details})
    assert r.status_code == 201, r.text
    return {**body, "client_id": r.json()["id"], "consent": CONSENT}


def store_case(advisor_id: str, *args) -> str:
    """store.create_case(advisor_id, title, case_input, ...) with a new client and consent."""
    ticked = consent.record({"id": advisor_id, "name": "Test"}, consent.CURRENT)
    return store.create_case(advisor_id, *args, client_id=store.create_client(advisor_id, "Meena Iyer"), consent=ticked)
