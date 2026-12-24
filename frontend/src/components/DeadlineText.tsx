import type { NextDeadline } from '../api/types'
import { urgency } from '../lib/cases'
import { showDate } from '../lib/labels'

/** Next deadline with days left: red when overdue, amber under 30 days. Days come from the API. */
export function DeadlineText({ deadline }: { deadline?: NextDeadline | null }) {
  if (!deadline) return <span className="text-muted">None open</span>
  const level = urgency(deadline)
  const overdue = level === 'overdue'
  const soon = level === 'soon'
  const colour = overdue ? 'text-chip-red font-semibold' : soon ? 'text-chip-amber font-semibold' : 'text-ink'
  const days = overdue
    ? `${deadline.days_late} day${deadline.days_late === 1 ? '' : 's'} overdue`
    : deadline.days_left === 0
      ? 'due today'
      : `${deadline.days_left} day${deadline.days_left === 1 ? '' : 's'} left`
  return (
    <span className="flex flex-col">
      <span>{deadline.what}</span>
      <span className={`text-sm ${colour}`}>
        {showDate(deadline.due)} · {days}
      </span>
    </span>
  )
}
