import type { UploadedDocument } from '../api/types'
import { PAPER_KINDS } from '../lib/papers'
import { useSourceDrawer } from '../lib/sourceDrawer'
import { Panel } from './Panel'

/** The papers this case was made from, and letters pasted later. Each opens as text in the drawer. */
export function DocumentsPanel({ documents, letters }: { documents: UploadedDocument[]; letters: string[] }) {
  const drawer = useSourceDrawer()
  const rows = [
    ...documents.map((d, i) => ({ source: `upload:${i + 1}`, name: d.name, about: PAPER_KINDS[d.kind] })),
    ...letters.map((n) => ({ source: n, name: n === 'insurer_reply' ? 'Insurer’s reply' : n, about: 'Pasted letter' })),
  ]
  return (
    <Panel id="documents" title="Documents">
      {rows.length === 0 && <p className="text-sm text-muted">None. This case was typed in.</p>}
      <ul className="flex flex-col gap-2 text-sm">
        {rows.map((r) => (
          <li key={r.source}>
            <button
              type="button"
              onClick={(e) => drawer.open({ source: r.source, quote: '' }, e.currentTarget)}
              className="min-h-11 w-full rounded-lg border border-line px-3 py-2 text-left hover:border-accent"
            >
              <span className="block break-words font-medium text-accent-strong">{r.name}</span>
              <span className="text-xs text-muted">{r.about}</span>
            </button>
          </li>
        ))}
      </ul>
    </Panel>
  )
}
