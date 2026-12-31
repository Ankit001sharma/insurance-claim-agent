"""Across cases and reference data: health, sources, rules, deadlines, approvals."""
import os

from fastapi import APIRouter, HTTPException, Request

from backend.agents.medical_evidence import POINTS as MEDICAL_POINTS
from backend.api import auth, views
from backend.api.schemas import (
    ApprovalRow,
    ConsentSentence,
    DeadlineRow,
    Health,
    Rules,
    Source,
)
from backend.core import consent, db, vocab
from backend.core.citations import source
from backend.core.clock import env_simulated_today, today
from backend.core.config import flag, settings
from backend.rules import deadlines

router = APIRouter(prefix="/api", tags=["overview"])


@router.get("/health", response_model=Health)
def health(request: Request) -> dict:
    """Open to everyone: whether sign-in is needed. Only a signed-in user also gets the settings shown on the
    Settings page (models, storage, fake agents, simulated date): nobody else needs them."""
    signed_in = auth.advisor_for(request.cookies) is not None
    if not signed_in:
        return {"ok": True, "today": today(), "password_required": auth.required(), "signed_in": False}
    return {"ok": True, "fake_agents": flag("AGENTS_FAKE"), "today": today(),
            "simulated_today_allowed": flag("ALLOW_SIMULATED_TODAY"),
            "simulated_today_setting": env_simulated_today(),
            "model_strong": settings.model_strong, "model_fast": settings.model_fast,
            "password_required": auth.required(), "signed_in": True,
            "storage": "postgres" if db.postgres_url() else "sqlite",
            # Cloud Run sets K_SERVICE; its disk is wiped when the instance stops.
            "storage_temporary": bool(os.getenv("K_SERVICE")) and not db.postgres_url()}


@router.get("/sources/{chunk_id}", response_model=Source)
def get_source(chunk_id: str) -> dict:
    """The passage a citation points to, with its document and page."""
    found = source(chunk_id)
    if not found:
        raise HTTPException(404, f"No passage '{chunk_id}'.")
    return found


@router.get("/rules", response_model=Rules)
def rules() -> dict:
    """Deadline rules (with sources and effective dates), event kinds, grounds/rules vocabulary, medical points."""
    return {"deadline_rules": deadlines.RULES,
            "event_kinds": {k: {f: list(v) if isinstance(v, tuple) else v for f, v in spec.items()}
                            for k, spec in deadlines.EVENT_KINDS.items()},
            "patient_grounds": vocab.PATIENT_GROUNDS, "insurer_grounds": vocab.INSURER_GROUNDS,
            "policy_rules": vocab.RULES, "medical_points": MEDICAL_POINTS}


@router.get("/consent", response_model=ConsentSentence)
def consent_sentence() -> dict:
    """The sentence an advisor ticks before papers are uploaded or a case is made. Send its version back."""
    return consent.current()


@router.get("/deadlines", response_model=list[DeadlineRow])
def all_deadlines(advisor: auth.CurrentAdvisor) -> list[dict]:
    """Every open or overdue deadline across the advisor's cases, soonest first."""
    return views.all_deadlines(advisor["id"])


@router.get("/approvals", response_model=list[ApprovalRow])
def approvals(advisor: auth.CurrentAdvisor) -> list[dict]:
    """Drafts waiting for a human to approve them."""
    return views.all_approvals(advisor["id"])
