"""Turns store rows and lifecycle state into the API's response shapes. No business rules here:
stages, deadlines and actions come from backend/rules and backend/graph/lifecycle as they are.
advisor_id: who is asking; the store leaves out cases they may not see."""
from backend import store
from backend.agents.single_agent import render_case
from backend.api import owned_lifecycle as owned
from backend.core.clock import today
from backend.graph import lifecycle
from backend.rules.deadlines import as_of
from backend.rules.stay import stay_facts

STATUS_KEYS = ("today", "stage", "deadlines", "actions", "warnings", "assumptions", "recommendation",
               "penalty_due_inr", "amounts", "last_error")


def lifecycle_state(advisor_id, case_id: str) -> dict | None:
    """The lifecycle status mapped to schemas.Lifecycle, or None if the case is not opened yet."""
    try:
        st = owned.status(advisor_id, case_id)
    except KeyError:
        return None
    status = st["status"]
    out = {k: status.get(k) for k in STATUS_KEYS if status.get(k) is not None}
    out.update(waiting=st["waiting"], events=st["events"], drafts=st["drafts"], advice=st["advice"],
               reply_reading=st["reply_reading"], documents=sorted(st["documents"]), letters=st["documents"],
               log=st["log"])
    return out


def _deadlines(state: dict | None) -> list[dict]:
    """Open and overdue deadlines, counted from today. None once the case is closed (the user closing it
    leaves the last assessment's deadlines in place, but nobody has to meet them any more)."""
    if not state or state.get("stage") in lifecycle.CLOSED:
        return []
    now = today()
    return [as_of(d, now) for d in state.get("deadlines", []) if d.get("status") in ("open", "overdue")]


def _pending(state: dict | None) -> list[dict]:
    if not state or not state["waiting"]:
        return []
    wanted = {a.get("draft") for a in state.get("actions", []) if a["action"] == "approve_draft"}
    return [{"kind": kind, "version": d.get("version"), "subject": d.get("subject"), "drafted_on": d.get("drafted_on"),
             "for_action": next((a for a, k in lifecycle.DRAFT_FOR.items() if k == kind), None)}
            for kind, d in state["drafts"].items() if d.get("status") == "draft" and kind in wanted]


def _soonest(deadlines: list[dict]) -> list[dict]:
    return sorted(deadlines, key=lambda d: d["due"])


def client(advisor_id, row: dict) -> dict:
    """mine: a new case can be made for this client (an admin also sees other advisors' clients)."""
    return {**{k: row[k] for k in ("id", "name", "phone", "email", "created_at", "case_count")},
            "mine": row["owner_advisor_id"] == advisor_id}


def _client_ref(case: dict) -> dict | None:
    """None for a case from before clients were added."""
    return {"id": case["client_id"], "name": case["client_name"]} if case["client_name"] else None


def summary(advisor_id, case: dict) -> dict:
    state = lifecycle_state(advisor_id, case["id"]) if case["job_status"] == "done" else None
    deadlines = _soonest(_deadlines(state))
    return {"id": case["id"], "title": case["title"], "client": _client_ref(case), "insurer": case["case_input"].get("insurer", ""),
            "rejection_reason": case["case_input"].get("rejection_reason_as_written", ""),
            "created_at": case["created_at"], "job_status": case["job_status"],
            "decision": (case.get("full_assessment") or {}).get("decision"),
            "stage": (state or {}).get("stage"),
            "next_deadline": deadlines[0] if deadlines else None,
            "approvals_pending": len(_pending(state))}


def detail(advisor_id, case: dict) -> dict:
    facts = case["case_input"].get("facts") or {}
    state = lifecycle_state(advisor_id, case["id"]) if case["job_status"] == "done" else None
    deadlines = _soonest(_deadlines(state))
    return {**{k: case[k] for k in ("id", "title", "created_at", "case_input", "rejection_date",
                                    "job_status", "job_error", "consent")},
            "client": _client_ref(case),
            "stay": stay_facts(facts.get("admission"), facts.get("discharge"), facts.get("hours_in_hospital")),
            "next_deadline": deadlines[0] if deadlines else None,
            "case_text": render_case(case["case_input"]),
            "trace_url": (case.get("full_assessment") or {}).get("trace_url"),
            "assessment": case.get("full_assessment"),
            "lifecycle": state, **store.get_uploads(advisor_id, case["id"])}


def all_deadlines(advisor_id) -> list[dict]:
    """Open and overdue deadlines of open cases, soonest first, each with its case's id, title, insurer and
    owner (who gets the reminder; the API's answers leave the owner out)."""
    rows = []
    for case in store.list_cases(advisor_id):
        if case["job_status"] != "done":
            continue
        for d in _deadlines(lifecycle_state(advisor_id, case["id"])):
            rows.append({**d, "case_id": case["id"], "case_title": case["title"],
                         "insurer": case["case_input"].get("insurer", ""),
                         "owner_advisor_id": case["owner_advisor_id"]})
    return _soonest(rows)


def all_approvals(advisor_id) -> list[dict]:
    rows = []
    for case in store.list_cases(advisor_id):
        if case["job_status"] == "done":
            rows += [{**p, "case_id": case["id"], "case_title": case["title"]}
                     for p in _pending(lifecycle_state(advisor_id, case["id"]))]
    rows.sort(key=lambda r: r["case_id"], reverse=True)                 # newest case first, then
    rows.sort(key=lambda r: r.get("drafted_on") or "", reverse=True)    # newest draft first (stable)
    return rows
