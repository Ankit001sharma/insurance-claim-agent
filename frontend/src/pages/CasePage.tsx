import { useEffect } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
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
import { PrimaryAction } from '../components/PrimaryAction'
import { SourceDrawerProvider } from '../components/SourceDrawerProvider'
import { stageLabel } from '../lib/labels'
import { usePageTitle } from '../lib/usePageTitle'

export function CasePage() {
  const { id = '' } = useParams()
  const query = useCase(id)
  usePageTitle(query.data ? `${id}: ${query.data.title}` : id)
  const item = query.data
  const assessing = item?.job_status === 'queued' || item?.job_status === 'running'
  const steps = useProgress(id, Boolean(item) && !assessing)
  const { hash } = useLocation()
  const ready = item?.job_status === 'done'
  useEffect(() => {
    if (hash && ready) document.getElementById(hash.slice(1))?.scrollIntoView()   // e.g. #record from the draft page
  }, [hash, ready])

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
        <header className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <nav aria-label="Breadcrumb" className="mb-2 text-sm text-muted">
              <Link to="/cases" className="hover:underline">Cases</Link> / {item.id}
            </nav>
            <h1 id="case-title" className="text-2xl font-bold">{reason}</h1>
            <div className="mt-2 flex flex-wrap gap-2">
              {item.lifecycle && <Chip tone="grey">{stageLabel(item.lifecycle.stage)}</Chip>}
              <DecisionChip jobStatus={item.job_status} decision={item.assessment?.decision ?? null} />
              <Chip tone="grey">{String(item.case_input.insurer ?? '')}</Chip>
            </div>
          </div>
          {item.job_status === 'done' && <PrimaryAction caseId={item.id} life={item.lifecycle} />}
        </header>

        {assessing && <LiveAssessment caseId={item.id} />}
        {item.job_status === 'failed' && <FailedAssessment caseId={item.id} error={item.job_error} />}
        {item.job_status === 'done' && <CaseWorkspace item={item} steps={steps.data ?? []} />}
      </article>
    </SourceDrawerProvider>
  )
}
