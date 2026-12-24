import { Link } from 'react-router-dom'
import { useApprovals } from '../api/queries'
import { Empty } from '../components/Empty'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import { DRAFT_LABELS, showDate } from '../lib/labels'
import { usePageTitle } from '../lib/usePageTitle'
import { FileText } from 'lucide-react'
import { ButtonLink } from '../components/ui/Button'
import { IconBadge } from '../components/ui/IconBadge'
import { PageHeader } from '../components/ui/PageHeader'

/** Drafts waiting for a human to approve them, newest first (order from the API). */
export function ApprovalsPage() {
  usePageTitle('Approvals')
  const approvals = useApprovals()
  return (
    <section aria-labelledby="approvals-title">
      <PageHeader id="approvals-title" title="Approvals" description="Letters drafted for your cases, waiting for you to read and approve them." className="mb-6" />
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
            <li key={`${a.case_id}-${a.kind}`} className="flex flex-wrap items-center gap-4 rounded-card bg-white p-4 shadow-card md:p-5">
              <IconBadge icon={FileText} tone="amber" />
              <div className="min-w-0 flex-1">
                <p className="font-semibold">{DRAFT_LABELS[a.kind]}</p>
                <p className="text-sm text-muted">
                  <Link to={`/cases/${a.case_id}`} className="font-medium text-accent-strong hover:underline">{a.case_id}</Link> · {a.case_title}
                </p>
                <p className="text-xs text-muted">
                  Version {a.version}
                  {a.drafted_on && ` · written ${showDate(a.drafted_on)}`}
                </p>
              </div>
              <ButtonLink to={`/cases/${a.case_id}/drafts/${a.kind}`}>
                Review
              </ButtonLink>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
