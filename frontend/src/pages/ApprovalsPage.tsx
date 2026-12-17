import { Link } from 'react-router-dom'
import { useApprovals } from '../api/queries'
import { Empty } from '../components/Empty'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import { DRAFT_LABELS, showDate } from '../lib/labels'
import { usePageTitle } from '../lib/usePageTitle'

/** Drafts waiting for a human to approve them, newest first (order from the API). */
export function ApprovalsPage() {
  usePageTitle('Approvals')
  const approvals = useApprovals()
  return (
    <section aria-labelledby="approvals-title">
      <h1 id="approvals-title" className="mb-6 text-2xl font-bold">Approvals</h1>
      {approvals.isPending && <Loading what="approvals" />}
      {approvals.isError && <ErrorMessage error={approvals.error} onRetry={() => approvals.refetch()} />}
      {approvals.data?.length === 0 && (
        <Empty title="Nothing waiting for approval">
          <p>When a letter is drafted for one of your cases, it appears here until you approve it.</p>
        </Empty>
      )}
      {approvals.data && approvals.data.length > 0 && (
        <ul className="flex flex-col gap-3">
          {approvals.data.map((a) => (
            <li key={`${a.case_id}-${a.kind}`} className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-line bg-white p-4">
              <div className="min-w-0">
                <p className="font-semibold">{DRAFT_LABELS[a.kind]}</p>
                <p className="text-sm text-muted">
                  <Link to={`/cases/${a.case_id}`} className="text-accent hover:underline">{a.case_id}</Link> · {a.case_title}
                </p>
                <p className="text-xs text-muted">
                  Version {a.version}
                  {a.drafted_on && ` · written ${showDate(a.drafted_on)}`}
                </p>
              </div>
              <Link to={`/cases/${a.case_id}/drafts/${a.kind}`} className="inline-flex min-h-11 items-center rounded-lg bg-accent px-4 font-semibold text-white hover:bg-chip-blue">
                Review
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
