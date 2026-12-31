"""/api/cases: create, list, read, watch the assessment live, and move the case along."""
import json
import time

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import StreamingResponse

from backend import store
from backend.agents.document_reader import check_sources
from backend.api import auth, jobs, views
from backend.api import owned_lifecycle as owned
from backend.api.schemas import (
    CaseDetail,
    CaseSummary,
    Created,
    Draft,
    DraftKind,
    EventIn,
    Lifecycle,
    NewCase,
    ProgressRow,
    ReplyIn,
    ReplyReading,
    RevisionIn,
)
from backend.core import consent
from backend.core.clock import today
from backend.rules.deadlines import EVENT_KINDS

router = APIRouter(prefix="/api/cases", tags=["cases"])
POLL_SECONDS = 0.25
HEARTBEAT_SECONDS = 15


def _open(advisor: dict, case_id: str) -> dict:
    """A case this advisor can act on: theirs (404 if not), assessed, and not closed."""
    case = store.require_case(advisor["id"], case_id)
    if case["job_status"] != "done":
        raise HTTPException(409, f"Case '{case_id}' is still being assessed ({case['job_status']}).")
    state = _state(advisor, case_id)
    if state is None or not state["waiting"]:
        raise HTTPException(409, f"Case '{case_id}' is closed.")
    return case


def _state(advisor: dict, case_id: str) -> dict | None:
    return views.lifecycle_state(advisor["id"], case_id)


@router.post("", response_model=Created, status_code=201)
def create_case(body: NewCase, advisor: auth.CurrentAdvisor) -> dict:
    """Store the case and start the assessment in the background (watch it on /stream). Refused without the
    client's consent (422) or a client of the advisor's own (404)."""
    if body.rejection_date and body.rejection_date > today():
        raise HTTPException(422, "rejection_date cannot be in the future.")
    data = body.model_dump(mode="json", exclude={"title", "rejection_date", "documents", "fact_sources",
                                              "client_id", "consent"})
    try:
        agreed = consent.record(advisor, body.consent.version)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    title = body.title or f"{body.insurer}: {body.facts.diagnosis}"
    rejected_on = body.rejection_date and body.rejection_date.isoformat()
    papers = body.model_dump(mode="json", include={"documents", "fact_sources"})
    sources = check_sources(data, rejected_on, papers["documents"], papers["fact_sources"])
    case_id = store.create_case(advisor["id"], title, data, rejected_on, papers["documents"], sources,
                                client_id=body.client_id, consent=agreed)
    jobs.submit_assessment(advisor["id"], case_id)
    return {"id": case_id, "job_status": store.require_case(advisor["id"], case_id)["job_status"]}


@router.get("", response_model=list[CaseSummary])
def list_cases(advisor: auth.CurrentAdvisor) -> list[dict]:
    """The advisor's own cases; every case for an admin."""
    return [views.summary(advisor["id"], c) for c in store.list_cases(advisor["id"])]


@router.get("/{case_id}", response_model=CaseDetail)
def get_case(case_id: str, advisor: auth.CurrentAdvisor) -> dict:
    return views.detail(advisor["id"], store.require_case(advisor["id"], case_id))


@router.get("/{case_id}/progress", response_model=list[ProgressRow])
def progress(case_id: str, advisor: auth.CurrentAdvisor, after: int = Query(0, ge=0)) -> list[dict]:
    """The assessment steps so far (the same rows /stream sends, without waiting)."""
    store.require_case(advisor["id"], case_id)
    return store.get_progress(advisor["id"], case_id, after)


def _sse(event: str, data: dict, event_id: int | None = None) -> str:
    head = f"id: {event_id}\n" if event_id is not None else ""
    return f"{head}event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def live_steps(advisor_id: str, case_id: str, start: int):
    """The stream's events, until the assessment ends or the advisor may no longer see the case (they were
    signed out by disabling the account: the sign-in check ran only when the stream was opened)."""
    seen, quiet_since = start, time.monotonic()
    while True:
        rows = store.get_progress(advisor_id, case_id, seen)
        for row in rows:
            seen = row["seq"]
            yield _sse("step", {k: row[k] for k in ("seq", "at", "agent", "did", "details")}, seen)
        if rows:
            quiet_since = time.monotonic()
        case = store.get_case(advisor_id, case_id)
        if case is None:
            return
        if case["job_status"] in ("done", "failed") and not store.get_progress(advisor_id, case_id, seen):
            yield _sse(case["job_status"], {"job_status": case["job_status"], "error": case["job_error"]})
            return
        if time.monotonic() - quiet_since >= HEARTBEAT_SECONDS:
            quiet_since = time.monotonic()
            yield ": heartbeat\n\n"
        time.sleep(POLL_SECONDS)


@router.get("/{case_id}/stream", response_class=StreamingResponse,
            responses={200: {"content": {"text/event-stream": {}},
                             "description": "Server-sent events: `step` (one per agent step, id = seq), then "
                                            "`done` or `failed`. A comment line every 15 s keeps it open."}})
def stream(case_id: str, advisor: auth.CurrentAdvisor,
           after: int = Query(0, ge=0, description="Send steps after this seq"),
           last_event_id: str | None = Header(None)):
    """Live assessment steps. Reconnecting with Last-Event-ID (or ?after=) skips steps already seen."""
    store.require_case(advisor["id"], case_id)
    start = int(last_event_id) if (last_event_id or "").isdigit() else after
    return StreamingResponse(live_steps(advisor["id"], case_id, start), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/{case_id}/retry", response_model=Created)
def retry(case_id: str, advisor: auth.CurrentAdvisor) -> dict:
    """Run a failed assessment again."""
    if store.require_case(advisor["id"], case_id)["job_status"] != "failed":
        raise HTTPException(409, "Only a failed assessment can be retried.")
    jobs.submit_assessment(advisor["id"], case_id)
    return {"id": case_id, "job_status": store.require_case(advisor["id"], case_id)["job_status"]}


@router.post("/{case_id}/events", response_model=Lifecycle)
def record_event(case_id: str, body: EventIn, advisor: auth.CurrentAdvisor) -> dict:
    """Record something that happened. A refused event comes back in `last_error` (HTTP 200).
    Only real events: the lifecycle's internal messages (a pasted letter, a re-check) have their own routes."""
    _open(advisor, case_id)
    if body.kind not in EVENT_KINDS:
        raise HTTPException(422, f"Unknown event '{body.kind}'. Use one of: {', '.join(EVENT_KINDS)}.")
    event = body.model_dump(mode="json", exclude_none=True)
    event["on"] = event.get("on") or today().isoformat()
    owned.record_event(advisor["id"], case_id, event)
    return _state(advisor, case_id)


@router.post("/{case_id}/check", response_model=Lifecycle)
def check(case_id: str, advisor: auth.CurrentAdvisor) -> dict:
    """Work out deadlines and next steps again on today's date."""
    _open(advisor, case_id)
    owned.check(advisor["id"], case_id)
    return _state(advisor, case_id)


@router.post("/{case_id}/reply", response_model=ReplyReading)
def read_reply(case_id: str, body: ReplyIn, advisor: auth.CurrentAdvisor) -> dict:
    """Read the insurer's reply. Returns the reading and a proposed event; nothing is recorded until
    the user posts that event (edited if needed) to /events."""
    _open(advisor, case_id)
    try:
        return owned.propose_reply(advisor["id"], case_id, body.text)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@router.get("/{case_id}/drafts/{kind}", response_model=Draft)
def get_draft(case_id: str, kind: DraftKind, advisor: auth.CurrentAdvisor) -> dict:
    store.require_case(advisor["id"], case_id)
    draft = ((_state(advisor, case_id) or {}).get("drafts") or {}).get(kind)
    if not draft:
        raise HTTPException(404, f"No {kind.replace('_', ' ')} draft yet.")
    return draft


@router.post("/{case_id}/drafts/{kind}/approve", response_model=Lifecycle)
def approve_draft(case_id: str, kind: DraftKind, advisor: auth.CurrentAdvisor) -> dict:
    """A human approves the draft. The user still sends it themselves."""
    _open(advisor, case_id)
    owned.approve_draft(advisor["id"], case_id, kind)
    return _state(advisor, case_id)


@router.post("/{case_id}/drafts/{kind}/revise", response_model=Lifecycle)
def revise_draft(case_id: str, kind: DraftKind, body: RevisionIn, advisor: auth.CurrentAdvisor) -> dict:
    """Ask for changes; the draft is rewritten with the note."""
    _open(advisor, case_id)
    owned.request_revision(advisor["id"], case_id, kind, body.note)
    return _state(advisor, case_id)
