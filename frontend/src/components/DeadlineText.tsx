import type { NextDeadline } from '../api/types'
import { showDate } from '../lib/labels'

const WARN_DAYS = 30

/** Next deadline with days left: red when overdue, amber under 30 days. Days come from the API. */
export function DeadlineText({ deadline }: { deadline?: NextDeadline | null }) {
  if (!deadline) return <span className="text-muted">None open</span>
  const overdue = deadline.status === 'overdue'
  const soon = !overdue && (deadline.days_left ?? WARN_DAYS) < WARN_DAYS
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
