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

export function shorten(text: string, max = 70): string {
  return text.length <= max ? text : `${text.slice(0, max - 1).trimEnd()}…`
}
