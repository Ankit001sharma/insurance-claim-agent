import { useEffect, useRef, type KeyboardEvent } from 'react'
import type { Citation, Scan, UploadedDocument } from '../api/types'
import { DocumentSource } from './DocumentSource'
import { SourceText } from './SourceText'
import { UploadSource } from './UploadSource'

type Props = { citation: Citation; caseText: string; letters: Record<string, string>; documents: UploadedDocument[]; scans: Record<string, Scan[]>; onClose: () => void }

/** Side drawer with a quote's source. Esc closes it; focus stays inside while open. */
export function SourceDrawer({ citation, caseText, letters, documents, scans, onClose }: Props) {
  const panel = useRef<HTMLDivElement>(null)
  const close = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    close.current?.focus()
  }, [citation])

  function onKeyDown(e: KeyboardEvent) {
    if (e.key === 'Escape') {
      e.stopPropagation()
      onClose()
      return
    }
    if (e.key !== 'Tab' || !panel.current) return
    const focusable = panel.current.querySelectorAll<HTMLElement>('button, a[href], [tabindex]:not([tabindex="-1"])')
    const first = focusable[0]
    const last = focusable[focusable.length - 1]
    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first.focus()
    }
  }

  const isCase = !citation.chunk_id && (!citation.source || citation.source === 'case')
  const upload = citation.source?.startsWith('upload:') ? documents[Number(citation.source.slice(7)) - 1] : undefined
  return (
    <div className="fixed inset-0 z-40" onKeyDown={onKeyDown}>
      <div className="absolute inset-0 bg-ink/30" onClick={onClose} aria-hidden="true" />
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby="source-title"
        className="absolute inset-y-0 right-0 flex w-full max-w-xl flex-col bg-white shadow-xl"
      >
        <div className="flex items-center justify-between border-b border-line p-4">
          <h2 id="source-title" className="text-lg font-semibold">
            {upload ? 'From your papers' : isCase ? 'From the case facts' : citation.chunk_id ? 'From the documents' : citation.source === 'insurer_reply' ? "From the insurer's reply" : 'From a letter'}
          </h2>
          <button
            ref={close}
            type="button"
            onClick={onClose}
            className="flex min-h-11 min-w-11 items-center justify-center rounded-lg border border-line"
          >
            <span className="sr-only">Close</span>
            <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-4">
          {citation.quote && (
            <p className="mb-3 text-sm text-muted">
              Quoted: <q className="text-ink">{citation.quote}</q>
            </p>
          )}
          {upload ? (
            <UploadSource document={upload} scans={scans[citation.source ?? ''] ?? []} page={citation.page} quote={citation.quote ?? ''} />
          ) : citation.chunk_id ? (
            <DocumentSource chunkId={citation.chunk_id} quote={citation.quote} />
          ) : isCase ? (
            <SourceText text={caseText} quote={citation.quote} />
          ) : citation.source && letters[citation.source] ? (
            <SourceText text={letters[citation.source]} quote={citation.quote} />
          ) : (
            <p className="text-sm text-muted">The letter it quotes is not stored with this case.</p>
          )}
        </div>
      </div>
    </div>
  )
}
