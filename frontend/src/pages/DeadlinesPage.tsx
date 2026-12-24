import { AlertTriangle, CalendarClock, CalendarDays, type LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useDeadlines } from '../api/queries'
import type { DeadlineRow } from '../api/types'
import { DeadlineStatusChip } from '../components/DeadlineStatusChip'
import { Empty } from '../components/Empty'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import { RuleLink } from '../components/RuleLink'
import { IconBadge } from '../components/ui/IconBadge'
import { PageHeader } from '../components/ui/PageHeader'
import type { Tone } from '../lib/labels'
import { showDate, WHO } from '../lib/labels'
import { CARD } from '../lib/ui'
import { usePageTitle } from '../lib/usePageTitle'

const WEEK = 7

type Group = { key: string; title: string; icon: LucideIcon; tone: Tone; dot: string; rows: DeadlineRow[] }

/** Overdue / due within a week / later, by the API's status and days left (no date maths here). */
function groups(rows: DeadlineRow[]): Group[] {
  const overdue = rows.filter((d) => d.status === 'overdue')
  const open = rows.filter((d) => d.status !== 'overdue')
  return [
    { key: 'overdue', title: 'Overdue', icon: AlertTriangle, tone: 'red', dot: 'bg-chip-red', rows: overdue },
    { key: 'week', title: 'This week', icon: CalendarClock, tone: 'amber', dot: 'bg-chip-amber', rows: open.filter((d) => (d.days_left ?? WEEK + 1) <= WEEK) },
    { key: 'later', title: 'Later', icon: CalendarDays, tone: 'blue', dot: 'bg-chip-blue', rows: open.filter((d) => (d.days_left ?? WEEK + 1) > WEEK) },
  ]
}

function Item({ d, dot }: { d: DeadlineRow; dot: string }) {
  return (
    <li className="relative pl-8">
      <span className={`absolute top-6 left-[3px] size-3 rounded-full ring-4 ring-page ${dot}`} aria-hidden="true" />
      <div className={`flex flex-col gap-2 p-4 sm:flex-row sm:items-start sm:gap-5 ${CARD}`}>
        <time dateTime={d.due} className="tabular shrink-0 font-display text-lg font-semibold sm:w-32">
          {showDate(d.due)}
        </time>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-medium">{d.what}</p>
            <DeadlineStatusChip deadline={d} />
          </div>
          <p className="text-sm text-muted">For {WHO[d.who] ?? d.who}</p>
          <div className="flex flex-wrap items-center gap-x-4 text-sm">
            <Link to={`/cases/${d.case_id}#deadlines`} className="inline-flex min-h-11 items-center font-medium text-accent-strong hover:underline">
              {d.case_id} · {d.case_title}
            </Link>
            <RuleLink rule={d.rule} />
          </div>
        </div>
      </div>
    </li>
  )
}

/** Open and overdue deadlines across cases, on a timeline. The API sorts by due date. */
export function DeadlinesPage() {
  usePageTitle('Deadlines')
  const deadlines = useDeadlines()
  const rows = deadlines.data ?? []
  return (
    <section aria-labelledby="deadlines-title">
      <PageHeader id="deadlines-title" title="Deadlines" description="Every open deadline across your cases, worked out by code from the rules library." className="mb-8" />
      {deadlines.isPending && <Loading what="deadlines" />}
      {deadlines.isError && <ErrorMessage error={deadlines.error} onRetry={() => deadlines.refetch()} />}
      {deadlines.data?.length === 0 && (
        <Empty title="No open deadlines">
          <p>Deadlines start when a complaint is sent to the insurer. They are worked out from the dates you record.</p>
        </Empty>
      )}
      {rows.length > 0 && (
        <div className="flex flex-col gap-8">
          {groups(rows)
            .filter((g) => g.rows.length > 0)
            .map((g) => (
              <section key={g.key} aria-labelledby={`deadlines-${g.key}`}>
                <h2 id={`deadlines-${g.key}`} className="mb-3 flex items-center gap-3 text-xl font-semibold">
                  <IconBadge icon={g.icon} tone={g.tone} size="sm" />
                  {g.title}
                  <span className="tabular rounded-full bg-chip-grey-bg px-2 py-0.5 font-sans text-xs text-chip-grey">{g.rows.length}</span>
                </h2>
                <ol className="relative ml-1 flex flex-col gap-3 before:absolute before:top-2 before:bottom-2 before:left-[8px] before:w-0.5 before:bg-line">
                  {g.rows.map((d) => (
                    <Item key={`${d.case_id}-${d.id}`} d={d} dot={g.dot} />
                  ))}
                </ol>
              </section>
            ))}
        </div>
      )}
    </section>
  )
}
