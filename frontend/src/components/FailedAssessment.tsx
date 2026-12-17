import { useRetryAssessment } from '../api/queries'
import { ErrorMessage } from './ErrorMessage'
import { Spinner } from './Spinner'

export function FailedAssessment({ caseId, error }: { caseId: string; error?: string | null }) {
  const retry = useRetryAssessment(caseId)
  return (
    <section role="alert" className="rounded-card border border-chip-red-bg bg-chip-red-bg p-4 text-chip-red md:p-6">
      <h2 className="text-lg font-semibold">The assessment failed</h2>
      <p className="mt-1 break-words">{error || 'No error message was recorded.'}</p>
      <button
        type="button"
        onClick={() => retry.mutate()}
        disabled={retry.isPending}
        className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-lg bg-chip-red px-4 font-semibold text-white disabled:opacity-60"
      >
        {retry.isPending && <Spinner label="Retrying" />} Retry
      </button>
      {retry.isError && (
        <div className="mt-3">
          <ErrorMessage error={retry.error} />
        </div>
      )}
    </section>
  )
}
