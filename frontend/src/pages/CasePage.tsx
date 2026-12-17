import { Link, useParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useCase, useProgress } from '../api/queries'
import { CaseOverview } from '../components/CaseOverview'
import { Chip } from '../components/Chip'
import { DecisionChip } from '../components/DecisionChip'
import { Empty } from '../components/Empty'
import { ErrorMessage } from '../components/ErrorMessage'
import { FailedAssessment } from '../components/FailedAssessment'
import { LiveAssessment } from '../components/LiveAssessment'
import { Loading } from '../components/Loading'
import { StepList } from '../components/StepList'
import { stageLabel } from '../lib/labels'

export function CasePage() {
  const { id = '' } = useParams()
  const query = useCase(id)
  const item = query.data
  const assessing = item?.job_status === 'queued' || item?.job_status === 'running'
  const steps = useProgress(id, Boolean(item) && !assessing)

  if (query.isPending) return <Loading what="the case" />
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
    <article aria-labelledby="case-title" className="flex flex-col gap-6">
      <header>
        <nav aria-label="Breadcrumb" className="mb-2 text-sm text-muted">
          <Link to="/cases" className="hover:underline">Cases</Link> / {item.id}
        </nav>
        <h1 id="case-title" className="text-2xl font-bold">{reason}</h1>
        <div className="mt-2 flex flex-wrap gap-2">
          <DecisionChip jobStatus={item.job_status} decision={(item.assessment?.decision as string | undefined) ?? null} />
          {item.lifecycle && <Chip tone="grey">{stageLabel(item.lifecycle.stage)}</Chip>}
          <Chip tone="grey">{String(item.case_input.insurer ?? '')}</Chip>
        </div>
      </header>

      {assessing && <LiveAssessment caseId={item.id} />}
      {item.job_status === 'failed' && <FailedAssessment caseId={item.id} error={item.job_error} />}
      {item.job_status === 'done' && <CaseOverview item={item} />}

      {!assessing && steps.data && steps.data.length > 0 && (
        <section aria-labelledby="steps-title" className="rounded-card border border-line bg-white p-4 md:p-6">
          <h2 id="steps-title" className="mb-4 text-lg font-semibold">What the agents did</h2>
          <StepList steps={steps.data} />
        </section>
      )}
    </article>
  )
}
