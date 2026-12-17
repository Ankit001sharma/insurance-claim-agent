import type { Lifecycle } from '../api/types'
import { DRAFT_LABELS, eventLabel, outcomeLabel, showDate, showRupees } from '../lib/labels'

/** What has been recorded so far, oldest first. */
export function EventHistory({ life }: { life: Lifecycle }) {
  const events = life.events ?? []
  if (events.length === 0) return <p className="text-sm text-muted">Nothing recorded yet.</p>
  return (
    <ol className="flex flex-col gap-1 text-sm">
      {events.map((e, i) => {
        const kind = String(e.kind)
        const details = [
          e.outcome ? outcomeLabel(kind, String(e.outcome)) : null,
          e.amount_offered_inr != null ? `offered ${showRupees(Number(e.amount_offered_inr))}` : null,
          e.draft ? DRAFT_LABELS[String(e.draft)] : null,
        ].filter(Boolean)
        return (
          <li key={i} className="flex gap-3">
            <time dateTime={String(e.on)} className="w-24 shrink-0 text-muted">{showDate(String(e.on))}</time>
            <span>
              {eventLabel(kind)}
              {details.length > 0 && <span className="text-muted"> ({details.join(', ')})</span>}
            </span>
          </li>
        )
      })}
    </ol>
  )
}
