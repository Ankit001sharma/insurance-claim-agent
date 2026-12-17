import { ApiError } from '../api/client'
import { useSource } from '../api/queries'
import { ErrorMessage } from './ErrorMessage'
import { Loading } from './Loading'
import { SourceText } from './SourceText'

export function DocumentSource({ chunkId, quote }: { chunkId: string; quote: string }) {
  const source = useSource(chunkId)
  if (source.isPending) return <Loading what="the passage" />
  if (source.error instanceof ApiError && source.error.status === 404) {
    return (
      <p className="rounded-lg bg-chip-amber-bg p-3 text-sm text-chip-amber">
        This passage ({chunkId}) is not in the document index, so it cannot be shown. The quote was: “{quote}”
      </p>
    )
  }
  if (source.isError) return <ErrorMessage error={source.error} onRetry={() => source.refetch()} />
  const s = source.data
  return (
    <div className="flex flex-col gap-3">
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
        <dt className="text-muted">Document</dt>
        <dd className="font-medium">{s.doc_title ?? s.doc_id}</dd>
        <dt className="text-muted">Page</dt>
        <dd>{s.page ?? '—'}</dd>
        {s.effective_date && (
          <>
            <dt className="text-muted">In force from</dt>
            <dd>{s.effective_date}</dd>
          </>
        )}
        <dt className="text-muted">Passage</dt>
        <dd className="font-mono text-xs">{s.chunk_id}</dd>
      </dl>
      <SourceText text={s.text} quote={quote} />
    </div>
  )
}
