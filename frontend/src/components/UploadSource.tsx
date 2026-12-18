import type { Scan, UploadedDocument } from '../api/types'
import { PAPER_KINDS } from '../lib/papers'
import { ScanPage } from './ScanPage'
import { SourceText } from './SourceText'

type Props = { document: UploadedDocument; scans: Scan[]; page?: number | null; quote: string }

/** The text of an uploaded paper, with the quote marked on its page. A scanned page shows its picture first,
 *  while the new case is being filled in (pictures are not stored with the case). */
export function UploadSource({ document, scans, page, quote }: Props) {
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm">
        <span className="break-words font-medium">{document.name}</span>
        <span className="text-muted"> ({PAPER_KINDS[document.kind]})</span>
      </p>
      {document.pages.map((p) => {
        const scan = scans.find((s) => s.page === p.page)
        const marked = p.page === page ? quote : ''
        return (
          <section key={p.page} aria-label={`Page ${p.page}`}>
            <h3 className="mb-1 text-sm font-semibold">Page {p.page}</h3>
            {scan && <ScanPage text={p.text} scan={scan} quote={marked} />}
            {p.scanned && (
              <p className="mb-2 text-sm text-chip-amber">
                This text was read from a picture and may have mistakes.{!scan && ' Compare it with your own copy.'}
              </p>
            )}
            <SourceText text={p.text} quote={marked} scroll={!scan} />
          </section>
        )
      })}
    </div>
  )
}
