import type { CaseSummary } from '../api/types'

/** Soonest next deadline first; cases with none after them, newest first. (Order only: due dates come from the API.) */
export function byNextDeadline(cases: CaseSummary[]): CaseSummary[] {
  return [...cases].sort((a, b) => {
    const da = a.next_deadline?.due
    const db = b.next_deadline?.due
    if (da && db && da !== db) return da < db ? -1 : 1
    if (da && !db) return -1
    if (!da && db) return 1
    return b.created_at.localeCompare(a.created_at)
  })
}

/** The clients who have cases in this list, by name. (Cases from before clients were added have none.) */
export function clientsOf(cases: CaseSummary[]): { id: string; name: string }[] {
  const byId = new Map(cases.flatMap((c) => (c.client ? [[c.client.id, c.client] as const] : [])))
  return [...byId.values()].sort((a, b) => a.name.localeCompare(b.name))
}

export function shorten(text: string, max = 70): string {
  return text.length <= max ? text : `${text.slice(0, max - 1).trimEnd()}…`
}

/** Under this many days left (counted by the API), a deadline shows as coming up soon. */
export const WARN_DAYS = 30

export type Urgency = 'overdue' | 'soon' | null

/** How pressing a case's next deadline is, from the API's status and days left. No date maths here. */
export function urgency(deadline: CaseSummary['next_deadline']): Urgency {
  if (!deadline) return null
  if (deadline.status === 'overdue') return 'overdue'
  return (deadline.days_left ?? WARN_DAYS) < WARN_DAYS ? 'soon' : null
}

/** Left edge colour for a row or card with a pressing deadline. */
export const URGENCY_EDGE: Record<NonNullable<Urgency>, string> = {
  overdue: 'shadow-[inset_3px_0_0_var(--color-chip-red)]',
  soon: 'shadow-[inset_3px_0_0_var(--color-chip-amber)]',
}

export type View = 'all' | 'needs_you' | 'waiting' | 'closed'

// Stages where the next step is the user's: record the rejection, send the complaint, act on the reply.
const USER_STAGES = new Set(['new', 'rejected', 'insurer_replied'])

/** Which list a case belongs in, from its stage and the API's flags (display grouping only). */
export function caseView(c: CaseSummary): Exclude<View, 'all'> {
  if (c.stage?.startsWith('closed')) return 'closed'
  if (c.job_status === 'failed') return 'needs_you'
  if (c.job_status === 'queued' || c.job_status === 'running') return 'waiting'   // the agents are working
  if (c.approvals_pending > 0 || c.next_deadline?.status === 'overdue') return 'needs_you'
  return USER_STAGES.has(c.stage ?? 'new') ? 'needs_you' : 'waiting'   // insurer, Ombudsman or payment
}

/** Counts for the overview cards. */
export function caseCounts(cases: CaseSummary[]) {
  const open = cases.filter((c) => caseView(c) !== 'closed')
  return {
    open: open.length,
    drafts: cases.reduce((n, c) => n + c.approvals_pending, 0),
    soon: open.filter((c) => urgency(c.next_deadline) === 'soon').length,
    overdue: open.filter((c) => urgency(c.next_deadline) === 'overdue').length,
  }
}

const NOT_NAME = new Set(['the', 'and', 'of', '&', 'insurance', 'company', 'co', 'co.', 'ltd', 'ltd.', 'limited', 'general'])

/** Two letters for an insurer's avatar: "Star Health and Allied Insurance" -> "SH". */
export function initials(name: string): string {
  const words = name.split(/\s+/).filter((w) => w && !NOT_NAME.has(w.toLowerCase()))
  if (words.length === 0) return name.slice(0, 2).toUpperCase() || '?'
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase()
  return (words[0][0] + words[1][0]).toUpperCase()
}
