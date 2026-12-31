import { Link, useParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useCase, useProgress } from '../api/queries'
import { CaseWorkspace } from '../components/CaseWorkspace'
import { Chip } from '../components/Chip'
import { DecisionChip } from '../components/DecisionChip'
import { Empty } from '../components/Empty'
import { ErrorMessage } from '../components/ErrorMessage'
import { FailedAssessment } from '../components/FailedAssessment'
import { LiveAssessment } from '../components/LiveAssessment'
import { Loading } from '../components/Loading'
import { SourceDrawerProvider } from '../components/SourceDrawerProvider'
import { stageLabel } from '../lib/labels'
import { usePageTitle } from '../lib/usePageTitle'
import { PageHeader } from '../components/ui/PageHeader'

export function CasePage() {
  const { id = '' } = useParams()
  const query = useCase(id)
  usePageTitle(query.data ? `${id}: ${query.data.title}` : id)
  const item = query.data
  const assessing = item?.job_status === 'queued' || item?.job_status === 'running'
  const steps = useProgress(id, Boolean(item) && !assessing)

  if (query.isPending) return <Loading what="the case" lines={8} />
  if (query.error instanceof ApiError && query.error.status === 404) {
    return (
      <Empty title={`No case ${id}`}>
        <Link to="/cases" className="text-accent underline">Back to cases</Link>
      </Empty>
    )
  }
  if (query.isError || !item) return <ErrorMessage error={query.error} onRetry={() => query.refetch()} />

  const reason = String(item.case_input.rejection_reason_as_written ?? item.title)
  return (
    <SourceDrawerProvider documents={item.documents} caseText={item.case_text} letters={item.lifecycle?.letters}>
      <article aria-labelledby="case-title" className="flex flex-col gap-6">
        <PageHeader
          id="case-title"
          title={reason}
          crumbs={[{ label: 'Cases', to: '/cases' }]}
          crumbLabel={item.id}
        >
          <p className="mb-2 text-sm text-muted">
            Client:{' '}
            {item.client
              ? <Link to={`/clients/${item.client.id}`} className="font-medium text-accent-strong hover:underline">{item.client.name}</Link>
              : 'none (this case was made before clients were added)'}
          </p>
          <div className="flex flex-wrap gap-2">
            <Chip tone="grey">{String(item.case_input.insurer ?? '')}</Chip>
            {item.lifecycle && <Chip tone="grey">{stageLabel(item.lifecycle.stage)}</Chip>}
            {item.job_status !== 'done' && <DecisionChip jobStatus={item.job_status} decision={item.assessment?.decision ?? null} />}
          </div>
        </PageHeader>

        {assessing && <LiveAssessment caseId={item.id} />}
        {item.job_status === 'failed' && <FailedAssessment caseId={item.id} error={item.job_error} />}
        {item.job_status === 'done' && <CaseWorkspace item={item} steps={steps.data ?? []} />}
      </article>
    </SourceDrawerProvider>
  )
}
