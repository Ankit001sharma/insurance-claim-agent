import type { Citation } from '../api/types'
import { words } from '../lib/labels'
import { useSourceDrawer } from '../lib/sourceDrawer'

function label(citation: Citation): string {
  if (citation.chunk_id || citation.source?.startsWith('upload:')) {
    const doc = citation.document ?? citation.chunk_id?.split(':')[0] ?? 'Your papers'
    const short = doc.length > 32 ? `${doc.slice(0, 31).trimEnd()}…` : doc
    return citation.page ? `${short}, p. ${citation.page}` : short
  }
  if (citation.source && citation.source !== 'case') return words(citation.source)
  return 'Case facts'
}

/** A quote's source. Click to see the passage with the quoted words marked. */
export function CitationChip({ citation }: { citation?: Citation | null }) {
  const drawer = useSourceDrawer()
  if (!citation || !citation.quote) return <span className="text-xs text-chip-amber">No quote given</span>
  return (
    <button
      type="button"
      data-citation
      onClick={(e) => drawer.open(citation, e.currentTarget)}
      className="inline-flex min-h-8 max-w-full items-center gap-1 rounded-full border border-line bg-page px-2.5 text-xs font-medium text-accent-strong transition-colors hover:border-accent hover:bg-accent-tint"
      title={`“${citation.quote}”`}
    >
      <svg viewBox="0 0 24 24" className="size-3.5 shrink-0" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
        <path d="M7 4h7l5 5v11H7z" />
        <path d="M14 4v5h5" />
      </svg>
      <span className="truncate">{label(citation)}</span>
      <span className="sr-only">: show the source of “{citation.quote}”</span>
    </button>
  )
}
