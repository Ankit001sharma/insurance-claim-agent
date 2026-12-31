import { FileUp } from 'lucide-react'
import { useRef, useState, type DragEvent } from 'react'
import { MAX_PAPERS, PAPER_KINDS, PAPER_TYPES, type Paper } from '../lib/papers'
import { buttonClass, CARD } from '../lib/ui'
import { ErrorMessage } from './ErrorMessage'
import { PaperRow } from './PaperRow'
import { Spinner } from './Spinner'

type Props = {
  papers: Paper[]
  /** Papers can be added only once the client is chosen and their consent is ticked. */
  allowed: boolean
  onAdd: (files: File[]) => void
  onChange: (key: string, kind: Paper['kind']) => void
  onRemove: (key: string) => void
  onFind: () => void
  finding: boolean
  error: unknown
  found: number | null
}

/** Optional first step of a new case: drop or choose papers, say what each one is, then look for facts in them. */
export function PaperUpload({ papers, allowed, onAdd, onChange, onRemove, onFind, finding, error, found }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const [skipped, setSkipped] = useState<string[]>([])
  const read = papers.filter((p) => p.state === 'read')
  const unnamed = read.some((p) => !p.kind)
  const busy = papers.some((p) => p.state === 'reading')
  const full = papers.length >= MAX_PAPERS
  const locked = finding || full || !allowed

  function take(files: File[]) {
    setSkipped(files.filter((f) => !PAPER_TYPES.includes(f.type)).map((f) => f.name))
    const ok = files.filter((f) => PAPER_TYPES.includes(f.type))
    if (ok.length) onAdd(ok)
  }
  function onDragOver(e: DragEvent) {
    if (locked || !e.dataTransfer.types.includes('Files')) return
    e.preventDefault()
    e.dataTransfer.dropEffect = 'copy'
    setOver(true)
  }
  function onDrop(e: DragEvent) {
    setOver(false)
    if (locked) return
    e.preventDefault()
    take([...e.dataTransfer.files])
  }

  return (
    <section id="papers" aria-labelledby="papers-title" className={`scroll-mt-4 p-5 md:p-7 ${CARD}`}>
      <h2 id="papers-title" className="text-xl font-semibold">
        Start from your papers <span className="font-sans text-base font-normal text-muted">(optional)</span>
      </h2>
      <p className="mt-1 max-w-prose text-sm text-muted">
        Add the rejection letter, discharge summary and bill. Facts found in them appear under the fields below, with the words
        they come from. Nothing is filled in until you press “Use this”.
      </p>
      <p className="mt-3 rounded-lg bg-chip-amber-bg p-3 text-sm text-chip-amber">
        Use made-up papers only for now, not real medical records: their text is sent to the AI model.
      </p>

      {!allowed && (
        <p id="papers-locked" className="mt-3 text-sm font-medium">First choose the client and tick their consent, above.</p>
      )}
      <div
        onDragOver={onDragOver}
        onDragLeave={() => setOver(false)}
        onDrop={onDrop}
        className={`mt-4 flex flex-col items-center gap-3 rounded-xl border-2 border-dashed px-4 py-8 text-center transition-colors ${
          over ? 'border-accent bg-accent-tint' : 'border-line-strong bg-page'
        } ${locked ? 'opacity-60' : ''}`}
      >
        <span className="flex size-12 items-center justify-center rounded-full bg-white text-accent-strong shadow-card" aria-hidden="true">
          <FileUp className="size-6" strokeWidth={1.75} />
        </span>
        <p className="font-medium">
          <span className="hidden md:inline">Drop PDFs or photos here, or</span>
          <span className="md:hidden">Add PDFs or photos</span>
        </p>
        <button type="button" onClick={() => input.current?.click()} disabled={locked} aria-describedby={allowed ? undefined : 'papers-locked'} className={buttonClass('secondary', 'sm')}>
          {papers.length ? 'Choose more files' : 'Choose files'}
        </button>
        <p className="text-xs text-muted">PDF, JPG, PNG or WebP · up to {MAX_PAPERS} papers · clear photos work best</p>
      </div>
      <input
        ref={input}
        id="papers-input"
        type="file"
        accept={PAPER_TYPES.join(',')}
        multiple
        hidden
        onChange={(e) => {
          take([...(e.target.files ?? [])])
          e.target.value = ''
        }}
      />

      <div aria-live="polite">
        {skipped.length > 0 && (
          <p className="mt-3 text-sm text-chip-red">
            Not added (only PDF, JPG, PNG or WebP): {skipped.join(', ')}
          </p>
        )}
      </div>
      {full && <p className="mt-2 text-sm text-muted">{MAX_PAPERS} papers is the most for one case.</p>}

      {papers.length > 0 && (
        <ul className="mt-4 flex flex-col gap-3">
          {papers.map((p) => (
            <PaperRow key={p.key} paper={p} kinds={PAPER_KINDS} disabled={finding} onKind={(k) => onChange(p.key, k)} onRemove={() => onRemove(p.key)} />
          ))}
        </ul>
      )}

      {read.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button type="button" onClick={onFind} disabled={finding || busy || unnamed || !allowed} className={buttonClass()}>
            {finding && <Spinner label="Reading the papers" />}
            {finding ? 'Looking for facts…' : 'Find the facts'}
          </button>
          {unnamed && <span className="text-sm text-muted">Say what each paper is first.</span>}
        </div>
      )}

      <div aria-live="polite">
        {found !== null && (
          <p className="mt-3 text-sm">
            {found === 0
              ? 'No facts could be confirmed in these papers. Please type them in below.'
              : `${found} ${found === 1 ? 'field has' : 'fields have'} something found in your papers. Check each one below.`}
          </p>
        )}
      </div>
      {error != null && <div className="mt-3"><ErrorMessage error={error} /></div>}
    </section>
  )
}
