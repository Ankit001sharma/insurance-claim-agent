"""The case lifecycle (events, deadlines, drafts, approvals, letters) for one advisor. The API uses this and
never backend/graph/lifecycle directly, which knows cases by number only: here every call first checks that
the advisor may see the case, and raises store.NoSuchCase (a 404) if not. It also hides the client's name,
phone and email in any model call the step makes. tests/test_isolation_advisors.py fails if a route goes round it."""
from contextlib import contextmanager

from backend import store
from backend.core.privacy import hide_client
from backend.graph import lifecycle


@contextmanager
def _case(advisor_id, case_id: str):
    store.require_case(advisor_id, case_id)
    with hide_client(store.client_of_case(advisor_id, case_id)):
        yield


def status(advisor_id, case_id: str) -> dict:
    """KeyError if the case has not been opened in the lifecycle yet."""
    store.require_case(advisor_id, case_id)
    return lifecycle.status(case_id)


def record_event(advisor_id, case_id: str, event: dict) -> dict:
    with _case(advisor_id, case_id):
        return lifecycle.record_event(case_id, event)


def check(advisor_id, case_id: str) -> dict:
    with _case(advisor_id, case_id):
        return lifecycle.check(case_id)


def propose_reply(advisor_id, case_id: str, reply_text: str) -> dict:
    with _case(advisor_id, case_id):
        return lifecycle.propose_reply(case_id, reply_text)


def approve_draft(advisor_id, case_id: str, kind: str) -> dict:
    with _case(advisor_id, case_id):
        return lifecycle.approve_draft(case_id, kind)


def request_revision(advisor_id, case_id: str, kind: str, note: str) -> dict:
    with _case(advisor_id, case_id):
        return lifecycle.request_revision(case_id, kind, note)
