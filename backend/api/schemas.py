"""Request and response bodies. The frontend's types are generated from these (openapi.json),
so every field the UI reads is named here. Agent outputs (assessment, drafts, advice) keep the
shapes documented in docs/BUILD_PLAN.md and are passed through as objects."""
import re
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.store import clean_email

JobStatus = Literal["queued", "running", "done", "failed"]
DraftKind = Literal["insurer_complaint", "ombudsman_complaint"]


# ---------- requests ----------
class Facts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    admission: date
    discharge: date
    hours_in_hospital: float | None = Field(None, ge=0)
    diagnosis: str = Field(min_length=1, max_length=2_000)
    treatment_given: str = Field("", max_length=2_000)
    doctor_advised_admission: bool | None = None
    amount_claimed_inr: float | None = Field(None, ge=0)

    @model_validator(mode="after")
    def _order(self):
        if self.admission > self.discharge:
            raise ValueError("admission must be on or before discharge")
        return self


DocumentKind = Literal["rejection_letter", "discharge_summary", "hospital_bill", "doctor_note", "other"]


class DocumentPage(BaseModel):
    page: int = Field(ge=1)
    text: str = Field(max_length=100_000)
    scanned: bool = Field(False, description="Read from a picture by text recognition, so it may have mistakes")


class UploadedDocument(BaseModel):
    """The text of a paper the user uploaded. The file itself is not kept."""
    name: str = Field(min_length=1, max_length=200)
    kind: DocumentKind
    pages: list[DocumentPage] = Field(min_length=1, max_length=30)


class FactCitation(BaseModel):
    source: str = Field(description='"upload:1" is the first document in the list')
    document: str
    page: int
    quote: str = Field(max_length=10_000, description="Full lines of the page")
    value: str = Field(max_length=10_000, description="The words in the quote that state the fact")


class ConsentIn(BaseModel):
    """The advisor ticked the sentence from GET /api/consent."""
    model_config = ConfigDict(extra="forbid")
    agreed: Literal[True]
    version: str = Field(max_length=20, description="The version of the sentence that was shown")


class ClientIn(BaseModel):
    """A client's details. Never sent to the AI model (backend/core/privacy.py hide_client)."""
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=200)
    phone: str | None = Field(None, max_length=30)
    email: str | None = Field(None, max_length=254)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Enter the client's name.")
        if re.search(r'["\\\x00-\x1f\x7f]', value):       # privacy.known_names cannot hide a name with these
            raise ValueError("A name cannot contain double quotes or backslashes.")
        return value

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str | None) -> str | None:
        value = " ".join((value or "").split())
        if value and not (re.fullmatch(r"\+?[0-9 ().\-]+", value) and 7 <= len(re.sub(r"\D", "", value)) <= 15):
            raise ValueError("Enter a phone number, for example 98765 43210, or leave it empty.")
        return value or None

    @field_validator("email")
    @classmethod
    def _email(cls, value: str | None) -> str | None:
        return clean_email(value) if value and value.strip() else None


class DocumentsIn(BaseModel):
    client_id: str = Field(max_length=64, description="Whose papers they are: their details are hidden from the model")
    consent: ConsentIn
    documents: list[UploadedDocument] = Field(min_length=1, max_length=10)


class NewCase(BaseModel):
    """What the policyholder tells us, for one client who has agreed to it. Dates are ISO (YYYY-MM-DD)."""
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{
        "client_id": "3f0c6c1e6f0d4a55a3f1c1b0f4f8a9d2",
        "consent": {"agreed": True, "version": "1"},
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
    # Maximum lengths: every agent reads the case text, so its size is the cost of a case (audit B7).
    client_id: str = Field(max_length=64, description="One of the advisor's own clients (GET /api/clients)")
    consent: ConsentIn
    title: str | None = Field(None, max_length=200,
                              description="Shown in the cases list; made from insurer and diagnosis if left out")
    patient_name: str | None = Field(None, max_length=200, description=(
        "Optional. Never shown to the AI model: hidden wherever it appears in the papers and text "
        "(backend/core/privacy.py), and not part of the case text the agents read"))
    insurer: str = Field(min_length=1, max_length=200)
    rejection_reason_as_written: str = Field(min_length=1, max_length=2_000)
    rejection_date: date | None = Field(None, description="Date on the rejection letter; starts the deadlines")
    facts: Facts
    insurer_argument: str = Field("", max_length=10_000)
    complainant_argument: str = Field(min_length=1, max_length=10_000)
    documents: list[UploadedDocument] = Field([], max_length=10, description="Papers the facts were taken from")
    fact_sources: dict[str, list[FactCitation]] = Field({}, description=(
        "Field -> where its value is in the documents, for facts the user accepted. Checked again by code; one "
        "that no longer matches its field is left out."))

    @model_validator(mode="after")
    def _rejected_after_admission(self):
        if self.rejection_date and self.rejection_date < self.facts.admission:
            raise ValueError("rejection_date cannot be before admission")
        return self


class EventIn(BaseModel):
    """Something that happened (kinds and their fields: GET /api/rules -> event_kinds). Only these fields;
    whether they fit the kind is checked by backend/rules/deadlines.py (refusals come back in last_error)."""
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [
        {"kind": "complaint_sent", "on": "2025-01-25"},
        {"kind": "insurer_reply", "on": "2025-02-05", "outcome": "rejected", "ombudsman_details_given": True},
        {"kind": "insurer_reply", "on": "2025-02-05", "outcome": "partly", "amount_offered_inr": 30000,
         "ombudsman_details_given": True},
        {"kind": "decided_to_contest", "on": "2025-01-22"}]})
    kind: str = Field(min_length=1, max_length=40)
    on: date | None = Field(None, description="Defaults to today")
    outcome: str | None = Field(None, max_length=40, description="insurer_reply and award_received")
    amount_offered_inr: float | None = Field(None, ge=0, description="insurer_reply: what the insurer offered")
    ombudsman_details_given: bool | None = Field(None, description="insurer_reply: the letter gave them")
    draft: DraftKind | None = Field(None, description="draft_approved and draft_revision_requested")
    note: str | None = Field(None, max_length=2_000, description="draft_revision_requested: what to change")


class ReplyIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"text": (
        "Dated 05/02/2025. We regret we are unable to reconsider, as the treatment could be done as OPD. "
        "If not satisfied you may approach the Insurance Ombudsman.")}]})
    text: str = Field(min_length=20, max_length=50_000)


class RevisionIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"note": "Mention the doctor's certificate."}]})
    note: str = Field(min_length=3, max_length=2_000)


# ---------- responses ----------
class Scan(BaseModel):
    """The picture of a scanned page, for the user to compare with the text. Never stored."""
    page: int
    image: str = Field(description="A data: URL")
    boxes: list[list[float]] = Field(description="One per line of the page's text: left, top, right, bottom (0 to 1)")


class DocumentRead(BaseModel):
    pages: list[DocumentPage]
    unreadable_pages: list[int] = Field([], description="Pages on which no text could be read")
    scans: list[Scan] = []


class FoundFact(BaseModel):
    """A proposal. Nothing is used until the user accepts it."""
    field: str
    value: str = Field(description="As the form holds it: ISO dates, plain numbers, yes")
    citations: list[FactCitation]


class FoundFacts(BaseModel):
    facts: list[FoundFact] = Field(description="A field appears more than once when the papers disagree")
    dropped: int = Field(0, description="Proposals left out because code could not confirm them")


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


class ClientRef(BaseModel):
    id: str
    name: str


class ConsentSentence(BaseModel):
    version: str
    effective_date: date
    sentence: str


class ConsentRecord(BaseModel):
    """The client's consent as it was ticked for this case."""
    advisor_id: str
    advisor_name: str = Field(description="Who ticked it")
    at: str
    version: str
    sentence: str = Field(description="The exact words that were ticked")


class CaseSummary(BaseModel):
    id: str
    client: ClientRef | None = Field(None, description="Null for a case from before clients were added")
    title: str
    insurer: str
    rejection_reason: str
    created_at: str
    job_status: JobStatus
    decision: str | None = None
    stage: str | None = None
    next_deadline: NextDeadline | None = None
    approvals_pending: int = 0


class ClientRow(BaseModel):
    id: str
    name: str
    phone: str | None = None
    email: str | None = None
    created_at: str
    case_count: int
    mine: bool = Field(description="Belongs to the signed-in advisor, who can make a case for them")


class ClientDetail(ClientRow):
    cases: list[CaseSummary]


class Action(BaseModel):
    action: str = Field(description="What can be done now (ids: GET /api/rules is not needed; see deadlines.py)")
    why: str | None = None
    rule: str | None = Field(None, description="Deadline rule that allows it (GET /api/rules -> deadline_rules)")
    draft: DraftKind | None = Field(None, description="For approve_draft: which draft")


class Warning(BaseModel):
    warning: str
    rule: str | None = None


class DraftParagraph(BaseModel):
    purpose: str
    text: str
    citations: list["Citation"] = []


class RemovedParagraph(BaseModel):
    purpose: str | None = None
    text: str
    why: list[str] = Field([], description="Why it was left out (no source supports it, typed numbers...)")


class Draft(BaseModel):
    """A letter written by the drafter, checked by code. The user approves it and sends it themselves."""
    model_config = ConfigDict(extra="allow")
    kind: DraftKind
    status: Literal["draft", "approved"]
    version: int
    subject: str = ""
    paragraphs: list[DraftParagraph] = []
    removed: list[RemovedParagraph] = []
    placeholders_left: list[str] = Field([], description="Blanks like [POLICY NUMBER] for the user to fill in")
    problems: list[str] = []
    text: str = Field("", description="The whole letter as plain text")
    approved_on: date | None = None
    drafted_on: date | None = None


class AdviceReason(BaseModel):
    text: str
    rule: str | None = None
    quote: str | None = None


class AdviceOption(BaseModel):
    action: str
    what_it_involves: str
    by: str | None = None


class AdviceRecommendation(BaseModel):
    action: str
    reasons: list[AdviceReason] = []


class Advice(BaseModel):
    """The advisor's plain-words explanation of the open options (it can only recommend an open action)."""
    model_config = ConfigDict(extra="allow")
    stage: str | None = None
    explanation: str = ""
    options: list[AdviceOption] = []
    recommendation: AdviceRecommendation | None = None


class ReplyReason(BaseModel):
    reason: str
    new: bool = False
    citation: "Citation"


class ReplyReading(BaseModel):
    """What the reply reader found in the insurer's letter. Nothing is recorded until the user confirms
    proposed_event (edited if needed) by posting it to /events."""
    model_config = ConfigDict(extra="allow")
    outcome: Literal["resolved", "partly", "rejected", "unclear"]
    amount_offered_inr: float | None = None
    ombudsman_details_given: bool = False
    reasons: list[ReplyReason] = []
    new_grounds: list[ReplyReason] = []
    reply_date: date | None = None
    reply_date_text: str = ""
    dropped: int = 0
    needs_confirmation: list[str] = []
    proposed_event: dict[str, Any]


class Lifecycle(BaseModel):
    """Where the case stands (worked out by code from the events and today's date)."""
    waiting: bool
    today: date | None = None
    stage: str
    deadlines: list[Deadline] = []
    actions: list[Action] = []
    warnings: list[Warning] = []
    assumptions: list[str] = []
    recommendation: str | None = None
    penalty_due_inr: float = 0
    amounts: dict[str, Any] | None = None
    last_error: list[str] = []
    events: list[dict[str, Any]] = []
    drafts: dict[str, Draft] = {}
    advice: Advice | None = None
    reply_reading: ReplyReading | None = None
    documents: list[str] = Field([], description="Names of letters the user pasted (e.g. insurer_reply)")
    letters: dict[str, str] = Field({}, description="Their text, by name (citations with that source quote it)")
    log: list[dict[str, Any]] = []


class Stay(BaseModel):
    """Length of stay, worked out by backend/rules/stay.py (the browser never computes it)."""
    hours: float | None = None
    known: bool
    met_24h: bool | None = None
    text: str


# ---------- the team's answer (shapes made by backend/graph/team.py; extra fields are kept) ----------
class _Open(BaseModel):
    model_config = ConfigDict(extra="allow")


class Citation(_Open):
    """A case quote has source="case"; a document quote has chunk_id, page and document;
    a letter the user pasted has source set to its name (e.g. insurer_reply). Empty quote: none was given."""
    quote: str = ""
    source: str | None = None
    chunk_id: str | None = None
    page: int | None = None
    document: str | None = None


class Ground(_Open):
    ground: str
    explanation: str | None = None
    citation: Citation | None = None


class RuleUsed(_Open):
    rule: str
    explanation: str | None = None
    citation: Citation | None = None


class MedicalFinding(_Open):
    point: str
    finding: str | None = None
    quote: str
    source: Literal["record", "insurer_claim", "patient_claim"]


class MedicalEvidence(_Open):
    findings: list[MedicalFinding] | None = None
    missing: list[str] | None = None


class PolicyPassage(_Open):
    rule: str
    helps: str | None = None
    chunk_id: str
    quote: str
    document: str | None = None
    page: int | None = None
    applies_because: str | None = None


class Evidence(_Open):
    medical: MedicalEvidence | None = None
    policy: list[PolicyPassage] = []


class DebatePoint(_Open):
    ground: str
    claim: str
    citation: Citation | None = None


class DebateSide(_Open):
    side: str
    points: list[DebatePoint] = []
    weakness: str | None = None


class RebuttalAnswer(_Open):
    to: int = Field(description="Number of the other side's point (1 = first)")
    response: str
    citation: Citation | None = None
    unsupported_quote: bool = False


class Rebuttal(_Open):
    answers: list[RebuttalAnswer] = []
    concedes: list[int] = []


class Rebuttals(_Open):
    patient: Rebuttal | None = Field(None, description="The policyholder's answers to the insurer's points")
    insurer: Rebuttal | None = Field(None, description="The insurer's answers to the policyholder's points")


class Debate(_Open):
    patient: DebateSide | None = None
    insurer: DebateSide | None = None
    rebuttals: Rebuttals | None = None


class VerifierCheck(_Open):
    item: str = Field(description="G1, G2... for grounds, R1, R2... for rules, in order")
    name: str | None = None
    verdict: Literal["supports", "partly", "does_not_support"]
    reason: str | None = None


class Verification(_Open):
    checks: list[VerifierCheck] = []
    ignored_records: list[str] = []
    problems: list[str] = []


class Assessment(_Open):
    decision: Literal["contest", "accept"] | None = None
    summary: str | None = None
    confidence: str | None = None
    grounds: list[Ground] = []
    rules: list[RuleUsed] = []
    unresolved_problems: list[str] = []
    cost_usd: float | None = None
    evidence: Evidence | None = None
    debate: Debate | None = None
    verification: Verification | None = None
    judge_rounds: int | None = None
    team_log: list[dict[str, Any]] = []
    trace_url: str | None = None

    @field_validator("grounds", "rules", mode="before")
    @classmethod
    def _names_only(cls, items, info):
        """Older answers list rules (or grounds) by name only."""
        key = "rule" if info.field_name == "rules" else "ground"
        return [{key: i} if isinstance(i, str) else i for i in items or []]


class CaseDetail(BaseModel):
    id: str
    client: ClientRef | None = Field(None, description="Null for a case from before clients were added")
    consent: ConsentRecord | None = Field(None, description="Null for a case from before consent was recorded")
    title: str
    created_at: str
    case_input: dict[str, Any]
    rejection_date: date | None = None
    stay: Stay
    next_deadline: NextDeadline | None = Field(None, description="Soonest open or overdue deadline, counted from today")
    job_status: JobStatus
    job_error: str | None = None
    case_text: str = Field(description="The case as the agents read it; case citations quote this text")
    trace_url: str | None = Field(None, description="The assessment's trace in Langfuse, when tracing is on")
    assessment: Assessment | None = Field(None, description="The team's full answer")
    lifecycle: Lifecycle | None = Field(None, description="Present once the assessment is done")
    documents: list[UploadedDocument] = []
    fact_sources: dict[str, list[FactCitation]] = {}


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
    drafted_on: date | None = None


class DeadlineRule(BaseModel):
    says: str
    chunk_id: str | None = Field(None, description="The passage it comes from (GET /api/sources/{chunk_id})")
    quote: str | None = None
    source_note: str | None = Field(None, description="Where it comes from, when that is not in the index")


class Rules(BaseModel):
    deadline_rules: dict[str, DeadlineRule]
    event_kinds: dict[str, dict[str, Any]]
    patient_grounds: dict[str, str] = Field(description="Grounds for contesting: id -> plain words")
    insurer_grounds: dict[str, str] = Field(description="Grounds for the rejection: id -> plain words")
    policy_rules: dict[str, str]
    medical_points: dict[str, str] = Field(description="What the medical evidence agent looks for")


class Health(BaseModel):
    """Before sign-in only ok, today, password_required and signed_in are filled; the rest is null."""
    ok: bool
    today: date
    password_required: bool = False
    signed_in: bool = True
    fake_agents: bool | None = None
    simulated_today_allowed: bool | None = None
    simulated_today_setting: date | None = Field(None, description="SIMULATED_TODAY from .env (local runs only): "
                                                                   "every date in the app is this one")
    model_strong: str | None = None
    model_fast: str | None = None
    storage: Literal["sqlite", "postgres"] | None = None
    storage_temporary: bool | None = Field(None, description="True on Cloud Run without Postgres: cases are lost "
                                                             "when it restarts.")


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(max_length=200, description="At least 12 characters")


class Advisor(BaseModel):
    """The signed-in advisor. With sign-in off (local development) it is the built-in "local" advisor."""
    id: str
    email: str
    name: str
    firm: str
    irdai_licence: str | None = None
    role: Literal["admin", "advisor"]
    created_at: str | None = None
    last_login_at: str | None = None


class AdvisorRow(Advisor):
    active: bool


for _model in (DraftParagraph, ReplyReason, Draft, ReplyReading, Lifecycle):
    _model.model_rebuild()


# ---------- deadline reminders by email ----------
class Reminder(NextDeadline):
    case_id: str
    insurer: str = ""
    kind: str = Field(description="'30d', '7d', '1d' (the threshold reached) or 'overdue'")


class ReminderRun(BaseModel):
    today: date
    sent: bool = Field(description="True when an email went out")
    to: list[str] = []
    reminders: list[Reminder] = Field(description="Sent, or (when nothing was sent) due but not sent")


class SentReminder(BaseModel):
    case_id: str
    deadline_id: str
    what: str
    due: date
    kind: str
    sent_at: str


class ReminderSetup(BaseModel):
    email_ready: bool
    problems: list[str] = Field(description="Why reminders cannot be sent yet (empty when ready)")
    to: list[str]
    sender: str
    host: str
    days: list[int]
    app_url: str
    scheduler_ready: bool = Field(description="REMINDER_TOKEN is long enough, so Cloud Scheduler can start a run")
    due_now: list[Reminder] = Field(description="What the next run would send")
    recent: list[SentReminder]


class EmailSent(BaseModel):
    to: list[str]
