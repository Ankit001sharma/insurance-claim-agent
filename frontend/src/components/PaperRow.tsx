import type { DocumentKind } from '../api/types'
import type { Paper } from '../lib/papers'
import { ErrorMessage } from './ErrorMessage'
import { Spinner } from './Spinner'

type Props = {
  paper: Paper
  kinds: Record<DocumentKind, string>
  disabled: boolean
  onKind: (kind: Paper['kind']) => void
  onRemove: () => void
}

export function PaperRow({ paper, kinds, disabled, onKind, onRemove }: Props) {
  const id = `kind-${paper.key}`
  return (
    <li className="rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1 basis-48">
          <p className="break-words font-medium">{paper.name}</p>
          <p className="text-sm text-muted">
            {paper.state === 'reading' && <><Spinner label="Reading" /> Reading… (a scan can take a minute)</>}
            {paper.state === 'read' && `${paper.pages.length} ${paper.pages.length === 1 ? 'page' : 'pages'} read${paper.scans.length ? ', from a picture' : ''}`}
            {paper.state === 'failed' && 'Not used'}
          </p>
        </div>
        {paper.state === 'read' && (
          <div className="min-w-0 basis-64">
            <label htmlFor={id} className="sr-only">What is {paper.name}?</label>
            <select
              id={id}
              value={paper.kind}
              disabled={disabled}
              onChange={(e) => onKind(e.target.value as Paper['kind'])}
              className="min-h-11 w-full rounded-lg border border-line-strong bg-white px-3 focus:border-accent"
            >
              <option value="" disabled>What is this paper?</option>
              {Object.entries(kinds).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
        )}
        <button type="button" onClick={onRemove} disabled={disabled} className="min-h-11 rounded-lg px-3 text-sm font-semibold text-chip-red disabled:opacity-60">
          Remove<span className="sr-only"> {paper.name}</span>
        </button>
      </div>
      {paper.unreadable.length > 0 && (
        <p className="mt-2 text-sm text-chip-amber">
          {paper.unreadable.length === 1 ? 'Page' : 'Pages'} {paper.unreadable.join(', ')} could not be read (blank,
          handwritten or unclear). Type anything that is only there.
        </p>
      )}
      {paper.state === 'failed' && <div className="mt-2"><ErrorMessage error={paper.error} /></div>}
    </li>
  )
}
