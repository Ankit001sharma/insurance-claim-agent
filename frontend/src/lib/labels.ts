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

export type Tone = 'blue' | 'amber' | 'red' | 'green' | 'grey'

/** Agent name and badge colour for the timeline (as in the mockup). */
export const AGENTS: Record<string, { name: string; tone: Tone }> = {
  intake: { name: 'Intake', tone: 'grey' },
  case_manager: { name: 'Case manager', tone: 'grey' },
  policy_research: { name: 'Policy researcher', tone: 'blue' },
  medical_evidence: { name: 'Medical evidence', tone: 'green' },
  patient_advocate: { name: "Policyholder's advocate", tone: 'blue' },
  insurer_counsel: { name: "Insurer's counsel", tone: 'red' },
  rebuttal: { name: 'Rebuttal', tone: 'amber' },
  judge: { name: 'Judge', tone: 'amber' },
  verify: { name: 'Verifier', tone: 'green' },
}

export function agentInfo(agent: string): { name: string; tone: Tone } {
  return AGENTS[agent] ?? { name: agent.replaceAll('_', ' '), tone: 'grey' }
}

const DATE = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
const TIME = new Intl.DateTimeFormat('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })

/** "3 Jan 2025" from "2025-01-03" (formatting only; the API does all date arithmetic). */
export function showDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return DATE.format(new Date(y, m - 1, d))
}

export function showTime(iso: string): string {
  return TIME.format(new Date(iso))
}

export function showRupees(amount: number | null | undefined): string {
  if (amount === null || amount === undefined) return '—'
  return `Rs ${amount.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`
}
