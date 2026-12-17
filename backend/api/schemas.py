"""Request and response bodies. The frontend's types are generated from these (openapi.json),
so every field the UI reads is named here. Agent outputs (assessment, drafts, advice) keep the
shapes documented in docs/BUILD_PLAN.md and are passed through as objects."""
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

JobStatus = Literal["queued", "running", "done", "failed"]
DraftKind = Literal["insurer_complaint", "ombudsman_complaint"]


# ---------- requests ----------
class Facts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    admission: date
    discharge: date
    hours_in_hospital: float | None = Field(None, ge=0)
    diagnosis: str = Field(min_length=1)
    treatment_given: str = ""
    doctor_advised_admission: bool | None = None
    amount_claimed_inr: float | None = Field(None, ge=0)

    @model_validator(mode="after")
    def _order(self):
        if self.admission > self.discharge:
            raise ValueError("admission must be on or before discharge")
        return self


class NewCase(BaseModel):
    """What the policyholder tells us. Dates are ISO (YYYY-MM-DD)."""
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{
        "title": "Gastroenteritis claim, Star Health",
        "insurer": "Star Health",
        "rejection_reason_as_written": "Hospitalisation not justified; treatment could be done as OPD",
        "rejection_date": "2025-01-20",
        "facts": {"admission": "2025-01-03", "discharge": "2025-01-05", "hours_in_hospital": None,
                  "diagnosis": "Acute gastroenteritis with dehydration",
                  "treatment_given": "IV fluids, IV antibiotics", "doctor_advised_admission": True,
                  "amount_claimed_inr": 48500},
        "insurer_argument": "Patient was stable; oral medicines would have been enough.",
        "complainant_argument": "The doctor admitted me because I could not keep fluids down."}]})
    title: str | None = Field(None, description="Shown in the cases list; made from insurer and diagnosis if left out")
    insurer: str = Field(min_length=1)
    rejection_reason_as_written: str = Field(min_length=1)
    rejection_date: date | None = Field(None, description="Date on the rejection letter; starts the deadlines")
    facts: Facts
    insurer_argument: str = ""
    complainant_argument: str = Field(min_length=1)

    @model_validator(mode="after")
    def _rejected_after_admission(self):
        if self.rejection_date and self.rejection_date < self.facts.admission:
            raise ValueError("rejection_date cannot be before admission")
        return self


class EventIn(BaseModel):
    """Something that happened (kinds and their fields: GET /api/rules -> event_kinds)."""
    model_config = ConfigDict(extra="allow", json_schema_extra={"examples": [
        {"kind": "complaint_sent", "on": "2025-01-25"},
        {"kind": "insurer_reply", "on": "2025-02-05", "outcome": "rejected", "ombudsman_details_given": True},
        {"kind": "insurer_reply", "on": "2025-02-05", "outcome": "partly", "amount_offered_inr": 30000,
         "ombudsman_details_given": True},
        {"kind": "decided_to_contest", "on": "2025-01-22"}]})
    kind: str = Field(min_length=1)
    on: date | None = Field(None, description="Defaults to today")


class ReplyIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"text": (
        "Dated 05/02/2025. We regret we are unable to reconsider, as the treatment could be done as OPD. "
        "If not satisfied you may approach the Insurance Ombudsman.")}]})
    text: str = Field(min_length=20)


class RevisionIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"note": "Mention the doctor's certificate."}]})
    note: str = Field(min_length=3)


# ---------- responses ----------
class Created(BaseModel):
    id: str
    job_status: JobStatus


class Deadline(BaseModel):
    """Worked out by backend/rules/deadlines.py. days_left when open; days_late when overdue or missed."""
    id: str
    what: str
    who: str
    due: date
    status: Literal["open", "overdue", "met", "missed"]
    rule: str | None = None
    days_left: int | None = None
    days_late: int | None = None
    note: str | None = None


class NextDeadline(BaseModel):
    id: str
    what: str
    who: str
    due: date
    status: Literal["open", "overdue"]
    days_left: int | None = None
    days_late: int | None = None


class CaseSummary(BaseModel):
    id: str
    title: str
    insurer: str
    rejection_reason: str
    created_at: str
    job_status: JobStatus
    decision: str | None = None
    stage: str | None = None
    next_deadline: NextDeadline | None = None
    approvals_pending: int = 0


class Lifecycle(BaseModel):
    """Where the case stands (worked out by code from the events and today's date)."""
    waiting: bool
    today: date | None = None
    stage: str
    deadlines: list[Deadline] = []
    actions: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    assumptions: list[str] = []
    recommendation: str | None = None
    penalty_due_inr: float = 0
    amounts: dict[str, Any] | None = None
    last_error: list[str] = []
    events: list[dict[str, Any]] = []
    drafts: dict[str, dict[str, Any]] = {}
    advice: dict[str, Any] | None = None
    reply_reading: dict[str, Any] | None = None
    documents: list[str] = Field([], description="Names of letters the user pasted (e.g. insurer_reply)")
    log: list[dict[str, Any]] = []


class Stay(BaseModel):
    """Length of stay, worked out by backend/rules/stay.py (the browser never computes it)."""
    hours: float | None = None
    known: bool
    met_24h: bool | None = None
    text: str


class CaseDetail(BaseModel):
    id: str
    title: str
    created_at: str
    case_input: dict[str, Any]
    rejection_date: date | None = None
    stay: Stay
    next_deadline: NextDeadline | None = Field(None, description="Soonest open or overdue deadline, counted from today")
    job_status: JobStatus
    job_error: str | None = None
    assessment: dict[str, Any] | None = Field(None, description="The team's full answer")
    lifecycle: Lifecycle | None = Field(None, description="Present once the assessment is done")


class ProgressRow(BaseModel):
    seq: int
    at: str
    agent: str
    did: str
    details: dict[str, Any] = {}


class Source(BaseModel):
    chunk_id: str
    doc_id: str
    doc_title: str | None = None
    kind: str | None = None
    page: int | None = None
    text: str
    file: str | None = None
    effective_date: str | None = None


class DeadlineRow(NextDeadline):
    case_id: str
    case_title: str
    rule: str | None = None
    note: str | None = None


class ApprovalRow(BaseModel):
    case_id: str
    case_title: str
    kind: DraftKind
    version: int | None = None
    subject: str | None = None
    for_action: str | None = None


class Health(BaseModel):
    ok: bool
    fake_agents: bool
    today: date
