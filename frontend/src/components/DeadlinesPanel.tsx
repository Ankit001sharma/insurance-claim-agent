import type { Lifecycle } from '../api/types'
import { showDate, showRupees, WHO } from '../lib/labels'
import { DeadlineStatusChip } from './DeadlineStatusChip'
import { Panel } from './Panel'
import { RuleSource } from './RuleSource'
import { WarningsList } from './WarningsList'

/** Every deadline of the case (worked out by backend/rules/deadlines.py), then warnings and assumptions. */
export function DeadlinesPanel({ life }: { life: Lifecycle }) {
  const deadlines = [...(life.deadlines ?? [])].sort((a, b) => a.due.localeCompare(b.due))
  return (
    <Panel id="deadlines" title="Deadlines">
      {life.penalty_due_inr > 0 && (
        <p role="alert" className="mb-4 rounded-lg bg-chip-red-bg p-3 font-semibold text-chip-red">
          Penalty owed by the insurer so far: {showRupees(life.penalty_due_inr)}
        </p>
      )}
      {deadlines.length === 0 ? (
        <p className="text-sm text-muted">No deadlines yet. They start when the complaint is sent to the insurer.</p>
      ) : (
        <ol className="relative flex flex-col gap-4 border-l-2 border-line pl-5">
          {deadlines.map((d) => (
            <li key={d.id} className="relative">
              <span
                className={`absolute -left-[27px] top-1.5 size-3 rounded-full border-2 border-white ${
                  d.status === 'overdue' || d.status === 'missed' ? 'bg-chip-red' : d.status === 'met' ? 'bg-chip-green' : 'bg-accent'
                }`}
                aria-hidden="true"
              />
              <div className="flex flex-wrap items-center gap-2">
                <time dateTime={d.due} className="text-sm font-semibold">
                  {showDate(d.due)}
                </time>
                <DeadlineStatusChip deadline={d} />
              </div>
              <p className="mt-1 text-sm">
                {d.what} <span className="text-muted">({WHO[d.who] ?? d.who})</span>
              </p>
              {d.note && <p className="text-xs text-muted">Note: {d.note}</p>}
              <RuleSource rule={d.rule} />
            </li>
          ))}
        </ol>
      )}
      <WarningsList life={life} />
    </Panel>
  )
}
