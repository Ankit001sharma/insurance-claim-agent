import { useEffect, useState } from 'react'
import { useInvalidateCase } from '../api/queries'
import { watchAssessment } from '../api/stream'
import type { ProgressRow } from '../api/types'
import { Spinner } from './Spinner'
import { StepList } from './StepList'

/** Fills from /api/cases/:id/stream while the assessment runs; refetches the case when it ends. */
export function LiveAssessment({ caseId }: { caseId: string }) {
  const invalidate = useInvalidateCase()
  const [steps, setSteps] = useState<ProgressRow[]>([])
  const [lost, setLost] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    return watchAssessment(caseId, {
      onStep: (row) => setSteps((rows) => (rows.some((r) => r.seq === row.seq) ? rows : [...rows, row])),
      onEnd: () => void invalidate(caseId),
      onConnectionLost: () => setLost(true),
    })
  }, [caseId, attempt, invalidate])

  return (
    <section aria-labelledby="live-title" className="rounded-card border border-line bg-white p-4 md:p-6">
      <h2 id="live-title" className="flex items-center gap-2 text-lg font-semibold">
        <Spinner label="Assessment running" /> The agents are assessing this case
      </h2>
      <p className="mt-1 text-sm text-muted">Each step appears here as soon as an agent finishes it.</p>
      <div className="mt-4" aria-live="polite">
        {steps.length === 0 ? <p className="text-sm text-muted">Waiting for the first step…</p> : <StepList steps={steps} />}
      </div>
      {lost && (
        <div role="alert" className="mt-4 text-sm text-chip-red">
          Lost the connection to the server.{' '}
          <button
            type="button"
            className="min-h-11 font-semibold underline"
            onClick={() => {
              setLost(false)
              setAttempt((n) => n + 1)
            }}
          >
            Reconnect
          </button>
        </div>
      )}
    </section>
  )
}
