"""A claim's life after rejection, as a long-running LangGraph graph that pauses and resumes.

    assess (team: contest or accept) -> plan (deadlines by code) -> draft -> advise -> wait ⟲ (event) -> plan
                                                             -> END when the case is closed

`draft` writes the letter the next action needs (complaint to the insurer, complaint to the
Ombudsman) once, and again only when the user asks for changes. A human approves every draft; the
system never sends anything. `advise` explains the open options when they (or the stage) change.
propose_reply() reads a pasted insurer reply and proposes the event; the user confirms it.

`wait` pauses the graph (LangGraph interrupt) and saves its state (SQLite, or Postgres when
POSTGRES_URL is set: backend/core/db.py), keyed by case id. The
case can be resumed days later, by another process, when something happens (the insurer replies,
the Ombudsman passes an award), or just re-checked as the calendar moves on.

    status = open_case("C-1", case_input, claim_amount_inr=85000)
    status = record_event("C-1", {"kind": "complaint_sent", "on": "2025-01-15"})
    status = check("C-1")              # re-plan with today's date (deadlines may now be overdue)
    status = approve_draft("C-1", "insurer_complaint")
"""
import operator
import sqlite3
import sys
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt

from backend.core import db
from backend.core.clock import today
from backend.core.config import flag
from backend.core.privacy import known_names
from backend.core.tracing import span
from backend.graph.state import entry
from backend.rules.deadlines import DRAFT_KINDS, validate_event
from backend.rules.deadlines import assess as assess_deadlines

DB_PATH = Path(__file__).resolve().parents[2] / "data" / "app" / "cases.sqlite"
CLOSED = ("closed_paid", "closed_award_dismissed", "closed_by_user")
KEEP = ("decision", "summary", "confidence", "grounds", "rules", "unresolved_problems", "cost_usd")
DRAFT_FOR = {"send_complaint_to_insurer": "insurer_complaint", "file_with_ombudsman": "ombudsman_complaint"}
DONE_BY = {"insurer_complaint": "complaint_sent", "ombudsman_complaint": "ombudsman_filed"}
DOCUMENTS = ("insurer_reply",)
STALE_AFTER = {"ombudsman_complaint": ("insurer_reply",)}   # re-draft (if not filed) once these happen
LOG_LIMIT = 200          # log entries kept per case: every re-check adds one, and every step saves the whole state


def _recent(old: list[dict], new: list[dict]) -> list[dict]:
    """The log's reducer: append, then keep the last LOG_LIMIT entries."""
    return (old + new)[-LOG_LIMIT:]


# One change to a case at a time (a double click must not resume the same pause twice). In-process locks are
# enough while Cloud Run runs one instance (--max-instances 1, docs/DEPLOY.md); more instances would also
# need a database lock.
_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


@contextmanager
def _case_lock(case_id: str):
    with _LOCKS_GUARD:
        lock = _LOCKS.setdefault(case_id, threading.RLock())
    with lock:
        yield


class CaseRecord(TypedDict, total=False):
    case_id: str
    case_input: dict
    claim_amount_inr: float | None
    assessment: dict                               # the team's decision, kept short
    full_assessment: dict                          # the whole answer (evidence, debate, verifier) for drafts
    drafts: dict                                   # kind -> draft + status ("draft"|"approved"), version
    documents: dict                                # letters the user pasted, by name (e.g. insurer_reply)
    reply_reading: dict                            # the reply reader's reading of the insurer's reply
    advice: dict                                   # the advisor's explanation for the current stage
    events: Annotated[list[dict], operator.add]    # dated things that happened, in the order recorded
    status: dict                                   # deadlines, actions, warnings (worked out by code)
    last_error: list[str]                          # why the last event was refused, if it was
    log: Annotated[list[dict], _recent]            # what happened, most recent LOG_LIMIT entries


def _error_text(e: Exception) -> str:
    """For the case log and the server log, not for the user's screen."""
    return f"{type(e).__name__}: {e}"[:300]


def _full(answer: dict) -> dict:
    return {k: v for k, v in answer.items() if k != "trace"}


def _assess_node(assess_fn):
    def node(rec: CaseRecord) -> dict:
        if rec.get("assessment"):
            return {}
        with span("assess", as_type="agent"):
            answer = assess_fn(rec["case_input"])
        short = {k: answer.get(k) for k in KEEP}
        return {"assessment": short, "full_assessment": _full(answer),
                "log": entry("assess", f"decision: {short.get('decision')}")}
    return node


def plan(rec: CaseRecord) -> dict:
    """Code only: where the case stands today and what should happen next."""
    events = rec.get("events", [])
    status = assess_deadlines(events, today(), rec.get("claim_amount_inr"))
    kinds = {e["kind"] for e in events}
    decision = (rec.get("assessment") or {}).get("decision")
    if "closed_by_user" in kinds:
        status["stage"], status["actions"] = "closed_by_user", []
    elif decision == "accept" and "decided_to_contest" not in kinds and "complaint_sent" not in kinds:
        status["recommendation"] = ("The assessment found the rejection likely valid, so contesting is not "
                                    "advised. Record 'decided_to_contest' to go ahead anyway.")
        status["actions"] = [{"action": "review_assessment", "why": status["recommendation"], "rule": None}]
    elif decision == "contest":
        status["recommendation"] = "The assessment found grounds to contest the rejection."
    return {"status": status, "log": entry("plan", f"stage: {status['stage']}",
                                           actions=[a["action"] for a in status["actions"]])}


def _draft_events(events: list[dict], kind: str) -> list[dict]:
    return [e for e in events if e.get("draft") == kind
            and e["kind"] in ("draft_approved", "draft_revision_requested")]


def _with_amount(rec: CaseRecord) -> dict:
    """The case input, with the claim amount given when the case was opened if the facts lack one."""
    case_input, amount = rec["case_input"], rec.get("claim_amount_inr")
    facts = case_input.get("facts") or {}
    if amount is None or facts.get("amount_claimed_inr") is not None:
        return case_input
    return {**case_input, "facts": {**facts, "amount_claimed_inr": amount}}


def _draft_node(draft_fn):
    def node(rec: CaseRecord) -> dict:
        """Draft what the next action needs; re-draft after a revision request; note approvals."""
        events, drafts = rec.get("events", []), dict(rec.get("drafts") or {})
        status = {**rec["status"], "actions": list(rec["status"]["actions"]),
                  "warnings": list(rec["status"]["warnings"])}
        kinds = {e["kind"] for e in events}
        wanted = {DRAFT_FOR[a["action"]] for a in status["actions"] if a["action"] in DRAFT_FOR}
        if "rejection_received" not in kinds:
            wanted.discard("insurer_complaint")     # the complaint quotes the rejection letter's date
        log = []
        for kind in DRAFT_KINDS:
            old, mine = drafts.get(kind), _draft_events(events, kind)
            revisions = [e for e in mine if e["kind"] == "draft_revision_requested"]
            stale = bool(old) and DONE_BY[kind] not in kinds and any(
                k in kinds and k not in old.get("drafted_after", []) for k in STALE_AFTER.get(kind, ()))
            if old and len(revisions) < old["version"] and not stale:   # up to date: just note an approval
                if mine and mine[-1]["kind"] == "draft_approved" and old["status"] != "approved":
                    drafts[kind] = {**old, "status": "approved", "approved_on": mine[-1]["on"]}
                    log += entry("draft", f"{kind} v{old['version']} approved")
                continue
            if not old and kind not in wanted:
                continue
            notes = [revisions[-1]["note"]] if old and len(revisions) >= old["version"] else []
            if stale:
                notes.append("The insurer has replied since the last version: take its reply into account.")
            note = " ".join(notes) or None
            try:
                with span(f"draft {kind}", as_type="agent"), known_names(rec["case_input"].get("patient_name")):
                    new = draft_fn(kind, _with_amount(rec), rec.get("full_assessment") or rec.get("assessment"),
                                   status, events=events, note=note, extra_texts=rec.get("documents") or None)
            except Exception as e:  # noqa: BLE001 - a failed call: retried on the next check
                status["warnings"].append({"warning": f"Could not draft the {kind.replace('_', ' ')}. "
                                                      "It will be tried again at the next check.", "rule": None})
                log += entry("draft", f"{kind} failed", error=_error_text(e))
                print(f"[lifecycle] draft {kind} failed: {_error_text(e)}", file=sys.stderr)
                continue
            if new.get("refused"):
                status["warnings"].append({"warning": new["refused"], "rule": None})
                continue
            version = old["version"] + 1 if old else 1
            drafts[kind] = {**new, "status": "draft", "version": version, "approved_on": None,
                            "drafted_after": sorted(kinds), "drafted_on": today().isoformat()}
            log += entry("draft", f"drafted {kind} v{version}", removed=len(new.get("removed", [])),
                         problems=new.get("problems", []), cost_usd=new.get("cost_usd"))

        actions = []
        for a in status["actions"]:
            kind = DRAFT_FOR.get(a["action"])
            d = drafts.get(kind)
            if d and d["status"] != "approved":
                actions.append({"action": "approve_draft", "draft": kind, "rule": None,
                                "why": f"Review and approve the draft before sending it (version {d['version']})."})
                if d.get("problems"):
                    status["warnings"].append({"warning": f"The {kind.replace('_', ' ')} draft still has "
                                               f"problems: {'; '.join(d['problems'])}", "rule": None})
            actions.append(a)
        status["actions"] = actions
        for kind, done in DONE_BY.items():
            if done in kinds and (drafts.get(kind) or {}).get("status") != "approved":
                status["warnings"].append({"warning": f"'{done}' was recorded without an approved draft. That is "
                                           "fine if you wrote your own letter; keep a copy of what you sent.",
                                           "rule": None})
        return {"drafts": drafts, "status": status, "log": log}
    return node


def _advise_node(advise_fn):
    def node(rec: CaseRecord) -> dict:
        """Explain the options again only when the stage or the set of open options changes, not on
        every check (approving a draft does not count as a change)."""
        status = rec["status"]
        key = status["stage"] + ":" + ",".join(sorted({a["action"] for a in status["actions"]} - {"approve_draft"}))
        if not status["actions"] or (rec.get("advice") or {}).get("for") == key:
            return {}
        try:
            with span("advise", as_type="agent"), known_names(rec["case_input"].get("patient_name")):
                advice = advise_fn(status, rec.get("full_assessment") or rec.get("assessment"),
                                   reply_reading=rec.get("reply_reading"))
        except Exception as e:  # noqa: BLE001 - retried on the next pass
            warnings = status["warnings"] + [{"warning": "Could not prepare advice. It will be tried again at "
                                                         "the next check.", "rule": None}]
            print(f"[lifecycle] advice failed: {_error_text(e)}", file=sys.stderr)
            return {"status": {**status, "warnings": warnings}, "log": entry("advise", "failed", error=_error_text(e))}
        return {"advice": {**advice, "stage": status["stage"], "for": key},
                "log": entry("advise", f"advice for {status['stage']}",
                             recommends=(advice.get("recommendation") or {}).get("action"),
                             dropped=len(advice.get("dropped", [])), cost_usd=advice.get("cost_usd"))}
    return node


def _draft_event_problems(event: dict, drafts: dict) -> list[str]:
    """Approvals and revision requests must be about a draft that exists."""
    if event.get("kind") not in ("draft_approved", "draft_revision_requested"):
        return []
    d = drafts.get(event.get("draft"))
    if not d:
        return [f"There is no {str(event.get('draft')).replace('_', ' ')} draft yet."]
    if event["kind"] == "draft_approved" and d["status"] == "approved":
        return [f"Version {d['version']} of the {event['draft'].replace('_', ' ')} is already approved."]
    return []


def wait(rec: CaseRecord) -> dict:
    """Pause until an event (or a re-check) arrives. Invalid events are refused and explained."""
    payload = {**rec["status"], "assessment": rec.get("assessment"), "last_error": rec.get("last_error") or []}
    incoming = interrupt(payload)                       # the graph stops here and is saved
    if not isinstance(incoming, dict) or incoming.get("kind") == "check":
        return {"last_error": [], "log": entry("wait", "re-checked")}
    if incoming.get("kind") == "document":                # a pasted letter: kept, not an event
        name, text = str(incoming.get("name") or ""), str(incoming.get("text") or "")
        if name not in DOCUMENTS or not text.strip():
            return {"last_error": [f"A document needs a name ({', '.join(DOCUMENTS)}) and some text."],
                    "log": entry("wait", "refused document")}
        out = {"documents": {**(rec.get("documents") or {}), name: text}, "last_error": [],
               "log": entry("wait", f"stored {name} ({len(text)} characters)")}
        if incoming.get("reading"):
            out["reply_reading"] = incoming["reading"]
        return out
    problems = (validate_event(incoming, rec.get("events", []), today())
                or _draft_event_problems(incoming, rec.get("drafts") or {}))
    if problems:
        return {"last_error": problems, "log": entry("wait", f"refused {incoming.get('kind')}", problems=problems)}
    event = {k: v for k, v in incoming.items() if v is not None}
    return {"events": [event], "last_error": [], "log": entry("wait", f"recorded {event['kind']} on {event['on']}")}


def _after_plan(rec: CaseRecord) -> str:
    return END if rec["status"]["stage"] in CLOSED else "draft"


def build(assess_fn=None, checkpointer=None, draft_fn=None, advise_fn=None):
    """assess_fn / draft_fn / advise_fn: the team, the drafter and the advisor by default; tests pass fakes."""
    if assess_fn is None:
        from backend.graph.team import run as assess_fn
    if draft_fn is None:
        from backend.agents.drafter import draft as draft_fn
    if advise_fn is None:
        from backend.agents.advisor import advise as advise_fn
    g = StateGraph(CaseRecord)
    g.add_node("assess", _assess_node(assess_fn))
    g.add_node("plan", plan)
    g.add_node("draft", _draft_node(draft_fn))
    g.add_node("advise", _advise_node(advise_fn))
    g.add_node("wait", wait)
    g.set_entry_point("assess")
    g.add_edge("assess", "plan")
    g.add_conditional_edges("plan", _after_plan, {"draft": "draft", END: END})
    g.add_edge("draft", "advise")
    g.add_edge("advise", "wait")
    g.add_edge("wait", "plan")
    return g.compile(checkpointer=checkpointer or default_saver())


def sqlite_saver(path: Path | None = None):
    from langgraph.checkpoint.sqlite import SqliteSaver
    path = Path(path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(str(path), check_same_thread=False))


def default_saver():
    """Postgres when POSTGRES_URL is set, otherwise the SQLite file."""
    if not db.postgres_url():
        return sqlite_saver()
    from langgraph.checkpoint.postgres import PostgresSaver
    saver = PostgresSaver(db.pool())
    saver.setup()                                       # creates or upgrades its tables; safe to repeat
    return saver


# ---------- the API the rest of the app (and scripts/case.py) uses ----------
_GRAPH = [None]


def _fake() -> dict:
    """AGENTS_FAKE=1: canned assessment and fake drafter/advisor/reader (UI work, demos; no model calls)."""
    from backend.agents.fake import fake_agents
    return fake_agents() if flag("AGENTS_FAKE") else {}


def graph():
    if _GRAPH[0] is None:
        fake = _fake()
        fake.pop("read_fn", None)
        _GRAPH[0] = build(**fake)
    return _GRAPH[0]


def use(graph_):
    """Use another compiled graph (tests: fake assessor, in-memory checkpointer)."""
    _GRAPH[0] = graph_


def _config(case_id: str) -> dict:
    return {"configurable": {"thread_id": case_id}, "recursion_limit": 50}


def status(case_id: str) -> dict:
    """Current state of a case: values, whether it is waiting, and what it is waiting with."""
    snap = graph().get_state(_config(case_id))
    if not snap.values:
        raise KeyError(f"No case '{case_id}'.")
    waiting = [i.value for t in snap.tasks for i in (t.interrupts or [])]
    return {"case_id": case_id, "waiting": bool(waiting),
            "status": waiting[0] if waiting else {**snap.values.get("status", {}), "last_error": []},
            "events": snap.values.get("events", []), "assessment": snap.values.get("assessment"),
            "drafts": snap.values.get("drafts") or {}, "advice": snap.values.get("advice"),
            "documents": snap.values.get("documents") or {}, "reply_reading": snap.values.get("reply_reading"),
            "log": snap.values.get("log", [])}


def open_case(case_id: str, case_input: dict, claim_amount_inr: float | None = None,
              events: list[dict] | None = None, assessment: dict | None = None) -> dict:
    """Start a case. assessment: reuse an existing (full) answer instead of running the team."""
    with _case_lock(case_id):
        if graph().get_state(_config(case_id)).values:
            raise ValueError(f"Case '{case_id}' already exists.")
        start = {"case_id": case_id, "case_input": case_input, "claim_amount_inr": claim_amount_inr,
                 "events": [], "log": []}
        if assessment:
            start["assessment"] = {k: assessment.get(k) for k in KEEP}
            start["full_assessment"] = _full(assessment)
        graph().invoke(start, _config(case_id))
        for e in events or []:
            record_event(case_id, e)
        return status(case_id)


def forget(case_id: str) -> None:
    """Delete everything saved about a case. Only for one that was never fully opened (backend/api/jobs.py)."""
    with _case_lock(case_id):
        graph().checkpointer.delete_thread(case_id)


def record_event(case_id: str, event: dict) -> dict:
    """Resume a waiting case with something that happened. Refused events come back in last_error.
    One at a time per case: a second request waits, then sees what the first one recorded."""
    with _case_lock(case_id):
        if not status(case_id)["waiting"]:
            raise ValueError(f"Case '{case_id}' is closed.")
        graph().invoke(Command(resume=event), _config(case_id))
        return status(case_id)


def check(case_id: str) -> dict:
    """Re-plan with today's date and no new event (deadlines may have become overdue)."""
    return record_event(case_id, {"kind": "check"})


def propose_reply(case_id: str, reply_text: str, read_fn=None) -> dict:
    """Read the insurer's reply and return the reading with a proposed event. Nothing is recorded: the
    user confirms by passing the (possibly edited) reading["proposed_event"] to record_event. The letter
    is kept so later drafts can quote it."""
    if read_fn is None:
        read_fn = _fake().get("read_fn")
    if read_fn is None:
        from backend.agents.reply_reader import read_reply as read_fn
    st = status(case_id)
    if not st["waiting"]:
        raise ValueError(f"Case '{case_id}' is closed.")
    case_input = graph().get_state(_config(case_id)).values["case_input"]
    with known_names(case_input.get("patient_name")):
        reading = read_fn(reply_text, case_input)
    after = record_event(case_id, {"kind": "document", "name": "insurer_reply", "text": reply_text,
                                   "reading": reading})
    if after["status"].get("last_error"):
        raise ValueError("; ".join(after["status"]["last_error"]))
    return reading


def approve_draft(case_id: str, kind: str, on: str | None = None) -> dict:
    """A human approved the draft (they still send it themselves)."""
    return record_event(case_id, {"kind": "draft_approved", "draft": kind, "on": on or today().isoformat()})


def request_revision(case_id: str, kind: str, note: str) -> dict:
    """Ask for changes; the draft is re-written with the note and its version goes up."""
    return record_event(case_id, {"kind": "draft_revision_requested", "draft": kind, "note": note,
                                  "on": today().isoformat()})


def list_cases() -> list[str]:
    saver = graph().checkpointer
    return sorted({c.config["configurable"]["thread_id"] for c in saver.list(None)})
