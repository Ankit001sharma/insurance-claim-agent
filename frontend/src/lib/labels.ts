// Plain-words names for ids the API uses. Display only: no rules here.

export const STAGES: Record<string, string> = {
  new: 'New',
  rejected: 'Rejected: complaint not sent yet',
  complaint_with_insurer: 'Complaint with the insurer',
  insurer_replied: 'Insurer replied',
  at_ombudsman: 'With the Ombudsman',
  award_passed: 'Award passed',
  closed_paid: 'Closed: paid',
  closed_award_dismissed: 'Closed: award dismissed',
  closed_by_user: 'Closed by you',
}

export function stageLabel(stage: string | null | undefined): string {
  if (!stage) return '—'
  return STAGES[stage] ?? stage.replaceAll('_', ' ')
}

export type Tone = 'accent' | 'blue' | 'rose' | 'amber' | 'red' | 'green' | 'grey'

/** Agent name and badge colour for the timeline (as in the mockup). */
export const AGENTS: Record<string, { name: string; tone: Tone }> = {
  intake: { name: 'Intake', tone: 'grey' },
  case_manager: { name: 'Case manager', tone: 'grey' },
  policy_research: { name: 'Policy researcher', tone: 'blue' },
  medical_evidence: { name: 'Medical evidence', tone: 'green' },
  patient_advocate: { name: "Policyholder's advocate", tone: 'blue' },
  insurer_counsel: { name: "Insurer's counsel", tone: 'rose' },
  rebuttal: { name: 'Rebuttal', tone: 'amber' },
  judge: { name: 'Judge', tone: 'amber' },
  verify: { name: 'Verifier', tone: 'green' },
}

export function agentInfo(agent: string): { name: string; tone: Tone } {
  return AGENTS[agent] ?? { name: agent.replaceAll('_', ' '), tone: 'grey' }
}

const DATE = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
const DATE_TIME = new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
const TIME = new Intl.DateTimeFormat('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })

/** "3 Jan 2025" from "2025-01-03" (formatting only; the API does all date arithmetic). */
export function showDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return DATE.format(new Date(y, m - 1, d))
}

/** A moment (with its time zone), in the reader's own time. */
export function showDateTime(iso: string): string {
  return DATE_TIME.format(new Date(iso))
}

export function showTime(iso: string): string {
  return TIME.format(new Date(iso))
}

export function showRupees(amount: number | null | undefined): string {
  if (amount === null || amount === undefined) return '—'
  return `Rs ${amount.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`
}

/** Next actions (ids from backend/rules/deadlines.py): what the button says. */
export const ACTIONS: Record<string, string> = {
  approve_draft: 'Review draft',
  send_complaint_to_insurer: 'Send complaint to insurer',
  wait_for_insurer: "Record insurer's reply",
  file_with_ombudsman: 'File with Ombudsman',
  escalate_on_bima_bharosa: 'Escalate on Bima Bharosa',
  accept_offer: 'Accept offer',
  review_assessment: 'Review assessment',
}

export function actionLabel(action: string): string {
  return ACTIONS[action] ?? action.replaceAll('_', ' ')
}

export const FACT_LABELS: Record<string, string> = {
  admission: 'Admission',
  discharge: 'Discharge',
  hours_in_hospital: 'Hours in hospital',
  diagnosis: 'Diagnosis',
  treatment_given: 'Treatment given',
  doctor_advised_admission: 'Doctor advised admission',
  amount_claimed_inr: 'Amount claimed',
}

/** "evaluation_only_no_active_treatment" -> "Evaluation only no active treatment" (when no description is known). */
export function words(id: string): string {
  const text = id.replaceAll('_', ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

/** Which reminder it was: '30d' -> '30 days before', 'overdue' -> 'when it passed'. */
export function reminderLabel(kind: string): string {
  if (kind === 'overdue') return 'when it passed'
  const days = Number.parseInt(kind, 10)
  return Number.isNaN(days) ? kind : `${days} day${days === 1 ? '' : 's'} before`
}

/** Events a user records (ids from backend/rules/deadlines.py EVENT_KINDS). */
export const EVENT_LABELS: Record<string, string> = {
  rejection_received: 'Rejection letter received',
  complaint_sent: 'Complaint sent to the insurer',
  complaint_received: 'Insurer acknowledged the complaint',
  insurer_reply: 'Insurer replied to the complaint',
  bima_bharosa_filed: 'Complaint raised on Bima Bharosa',
  ombudsman_filed: 'Complaint filed with the Ombudsman',
  ombudsman_requirements_complete: 'Ombudsman has everything it asked for',
  award_received: "Ombudsman's award received",
  award_complied: 'Insurer paid as the award says',
  decided_to_contest: 'I decided to contest anyway',
  closed_by_user: 'Close the case (I accept the outcome)',
  draft_approved: 'Draft approved',
  draft_revision_requested: 'Asked for changes to a draft',
}

export function eventLabel(kind: string): string {
  return EVENT_LABELS[kind] ?? words(kind)
}

export function outcomeLabel(kind: string, outcome: string): string {
  if (kind === 'award_received') {
    return { allowed: 'Allowed (in my favour)', partly: 'Partly allowed', dismissed: 'Dismissed' }[outcome] ?? words(outcome)
  }
  return (
    { resolved: 'Resolved: they will pay', partly: 'Partly: they offer part of the claim', rejected: 'Rejected again', unclear: 'Not clear' }[outcome] ??
    words(outcome)
  )
}

export const DRAFT_LABELS: Record<string, string> = {
  insurer_complaint: 'Complaint to the insurer',
  ombudsman_complaint: 'Complaint to the Ombudsman',
}

/** After approving: what the user does next, and the event that records it. */
export const AFTER_APPROVAL: Record<string, { send: string; event: string }> = {
  insurer_complaint: { send: "Send it to the insurer's grievance officer yourself", event: 'complaint_sent' },
  ombudsman_complaint: { send: 'File it with the Insurance Ombudsman yourself (online or by post)', event: 'ombudsman_filed' },
}

export const WHO: Record<string, string> = { insurer: 'Insurer', policyholder: 'You', ombudsman: 'Ombudsman' }
