import { useRef } from 'react'
import { MAX_PAPERS, PAPER_KINDS, type Paper } from '../lib/papers'
import { ErrorMessage } from './ErrorMessage'
import { PaperRow } from './PaperRow'
import { Spinner } from './Spinner'

type Props = {
  papers: Paper[]
  onAdd: (files: File[]) => void
  onChange: (key: string, kind: Paper['kind']) => void
  onRemove: (key: string) => void
  onFind: () => void
  finding: boolean
  error: unknown
  found: number | null
}

/** Optional first step of a new case: add papers, say what each one is, then look for facts in them. */
export function PaperUpload({ papers, onAdd, onChange, onRemove, onFind, finding, error, found }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const read = papers.filter((p) => p.state === 'read')
  const unnamed = read.some((p) => !p.kind)
  const busy = papers.some((p) => p.state === 'reading')

  return (
    <section aria-labelledby="papers-title" className="rounded-card border border-line bg-white p-4 md:p-6">
      <h2 id="papers-title" className="text-lg font-semibold">
        Start from your papers <span className="font-normal text-muted">(optional)</span>
      </h2>
      <p className="mt-1 max-w-prose text-sm text-muted">
        Add the rejection letter, discharge summary and bill, as PDFs or clear photos. Facts found in them appear under the fields below,
        with the words they come from. Nothing is filled in until you press “Use this”.
      </p>
      <p className="mt-3 rounded-lg bg-chip-amber-bg p-3 text-sm text-chip-amber">
        Use made-up papers only for now, not real medical records: their text is sent to the AI model.
      </p>

      {papers.length > 0 && (
        <ul className="mt-4 flex flex-col gap-3">
          {papers.map((p) => (
            <PaperRow key={p.key} paper={p} kinds={PAPER_KINDS} disabled={finding} onKind={(k) => onChange(p.key, k)} onRemove={() => onRemove(p.key)} />
          ))}
        </ul>
      )}

      <input
        ref={input}
        id="papers-input"
        type="file"
        accept="application/pdf,image/jpeg,image/png,image/webp"
        multiple
        hidden
        onChange={(e) => {
          onAdd([...(e.target.files ?? [])])
          e.target.value = ''
        }}
      />
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => input.current?.click()}
          disabled={finding || papers.length >= MAX_PAPERS}
          className="min-h-11 rounded-lg border border-line bg-white px-4 font-semibold disabled:opacity-60"
        >
          {papers.length ? 'Add more' : 'Choose files'}
        </button>
        {read.length > 0 && (
          <button
            type="button"
            onClick={onFind}
            disabled={finding || busy || unnamed}
            className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-accent px-4 font-semibold text-white hover:bg-chip-blue disabled:opacity-60"
          >
            {finding && <Spinner label="Reading the papers" />}
            {finding ? 'Looking for facts…' : 'Find the facts'}
          </button>
        )}
        {unnamed && <span className="text-sm text-muted">Say what each paper is first.</span>}
      </div>
      {papers.length >= MAX_PAPERS && <p className="mt-2 text-sm text-muted">{MAX_PAPERS} papers is the most for one case.</p>}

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
