import { ApiError } from '../api/client'

export function ErrorMessage({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const text =
    error instanceof ApiError
      ? error.message
      : 'Could not reach Claim Fighter. Check your internet connection, then try again.'
  return (
    <div role="alert" className="rounded-card border border-chip-red-bg bg-chip-red-bg p-4 text-chip-red">
      <p>{text}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="mt-2 min-h-11 font-semibold underline">
          Try again
        </button>
      )}
    </div>
  )
}
