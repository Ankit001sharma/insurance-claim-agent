import type { ReplyReading } from '../api/types'
import { outcomeLabel, showDate, showRupees } from '../lib/labels'
import { CitationChip } from './CitationChip'

/** What the reply reader found. Every reason quotes the letter; anything code could not confirm is listed. */
export function ReplyReadingView({ reading }: { reading: ReplyReading }) {
  return (
    <div className="flex flex-col gap-3 text-sm">
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
        <dt className="text-muted">Outcome</dt>
        <dd className="font-medium">{outcomeLabel('insurer_reply', reading.outcome)}</dd>
        <dt className="text-muted">Letter dated</dt>
        <dd>{reading.reply_date ? showDate(reading.reply_date) : 'Not found'}</dd>
        <dt className="text-muted">Amount offered</dt>
        <dd>{showRupees(reading.amount_offered_inr)}</dd>
        <dt className="text-muted">Ombudsman's details</dt>
        <dd>{reading.ombudsman_details_given ? 'Given' : 'Not given'}</dd>
      </dl>
      {reading.reasons.length > 0 && (
        <div>
          <p className="font-medium">Their reasons</p>
          <ul className="mt-1 flex flex-col gap-2">
            {reading.reasons.map((r, i) => (
              <li key={i} className="rounded-lg border border-line p-2">
                <p>
                  {r.reason} {r.new && <span className="font-semibold text-chip-amber">(new reason)</span>}
                </p>
                <p className="text-muted">“{r.citation.quote}”</p>
                <CitationChip citation={r.citation} />
              </li>
            ))}
          </ul>
        </div>
      )}
      {reading.dropped > 0 && <p className="text-muted">{reading.dropped} reason(s) left out: the letter does not say them.</p>}
      {reading.needs_confirmation.length > 0 && (
        <div role="note" className="rounded-lg bg-chip-amber-bg p-3 text-chip-amber">
          <p className="font-semibold">Please check</p>
          <ul className="list-disc pl-5">
            {reading.needs_confirmation.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
