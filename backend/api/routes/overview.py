"""Across cases and reference data: health, sources, rules, deadlines, approvals."""
from fastapi import APIRouter, HTTPException

from backend.api import views
from backend.api.schemas import ApprovalRow, DeadlineRow, Health, Source
from backend.core import vocab
from backend.core.citations import source
from backend.core.clock import today
from backend.core.config import flag
from backend.rules import deadlines

router = APIRouter(prefix="/api", tags=["overview"])


@router.get("/health", response_model=Health)
def health() -> dict:
    return {"ok": True, "fake_agents": flag("AGENTS_FAKE"), "today": today()}


@router.get("/sources/{chunk_id}", response_model=Source)
def get_source(chunk_id: str) -> dict:
    """The passage a citation points to, with its document and page."""
    found = source(chunk_id)
    if not found:
        raise HTTPException(404, f"No passage '{chunk_id}'.")
    return found


@router.get("/rules", response_model=dict)
def rules() -> dict:
    """Deadline rules (with sources and effective dates), event kinds, and the grounds/rules vocabulary."""
    return {"deadline_rules": deadlines.RULES,
            "event_kinds": {k: {f: list(v) if isinstance(v, tuple) else v for f, v in spec.items()}
                            for k, spec in deadlines.EVENT_KINDS.items()},
            "patient_grounds": vocab.PATIENT_GROUNDS, "insurer_grounds": vocab.INSURER_GROUNDS,
            "policy_rules": vocab.RULES}


@router.get("/deadlines", response_model=list[DeadlineRow])
def all_deadlines() -> list[dict]:
    """Every open or overdue deadline across cases, soonest first."""
    return views.all_deadlines()


@router.get("/approvals", response_model=list[ApprovalRow])
def approvals() -> list[dict]:
    """Drafts waiting for a human to approve them."""
    return views.all_approvals()
