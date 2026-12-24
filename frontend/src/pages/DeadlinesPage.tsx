import { Link } from 'react-router-dom'
import { useDeadlines } from '../api/queries'
import { DeadlineStatusChip } from '../components/DeadlineStatusChip'
import { Empty } from '../components/Empty'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import { RuleLink } from '../components/RuleLink'
import { showDate, WHO } from '../lib/labels'
import { usePageTitle } from '../lib/usePageTitle'

/** Open and overdue deadlines across cases. The API sorts by due date, so overdue ones come first. */
export function DeadlinesPage() {
  usePageTitle('Deadlines')
  const deadlines = useDeadlines()
  const rows = deadlines.data ?? []
  const overdue = rows.filter((d) => d.status === 'overdue')
  const open = rows.filter((d) => d.status !== 'overdue')
  return (
    <section aria-labelledby="deadlines-title">
      <h1 id="deadlines-title" className="mb-6 text-2xl font-bold">Deadlines</h1>
      {deadlines.isPending && <Loading what="deadlines" />}
      {deadlines.isError && <ErrorMessage error={deadlines.error} onRetry={() => deadlines.refetch()} />}
      {deadlines.data?.length === 0 && (
        <Empty title="No open deadlines">
          <p>Deadlines start when a complaint is sent to the insurer. They are worked out from the dates you record.</p>
        </Empty>
      )}
      {rows.length > 0 && (
        <ul className="flex flex-col gap-3">
          {[...overdue, ...open].map((d) => (
            <li
              key={`${d.case_id}-${d.id}`}
              className={`rounded-card border bg-white p-4 shadow-card ${d.status === 'overdue' ? 'border-chip-red' : 'border-transparent'}`}
            >
              <div className="flex flex-wrap items-center gap-2">
                <time dateTime={d.due} className="font-semibold">{showDate(d.due)}</time>
                <DeadlineStatusChip deadline={d} />
              </div>
              <p className="mt-1">
                {d.what} <span className="text-muted">({WHO[d.who] ?? d.who})</span>
              </p>
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <Link to={`/cases/${d.case_id}#deadlines`} className="inline-flex min-h-11 items-center text-accent hover:underline">
                  {d.case_id} · {d.case_title}
                </Link>
                <RuleLink rule={d.rule} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
