import { Fragment } from 'react'
import { blankId, blankLabel } from '../lib/blanks'

const PIECES = /(\[[A-Z][A-Z ]+\])/

function goTo(blank: string) {
  const input = document.getElementById(blankId(blank))
  input?.scrollIntoView({ block: 'center' })
  input?.focus({ preventScroll: true })
}

/** One block of the letter. A blank still to fill looks like a form field and takes you to its input;
 *  a filled one shows the typed value. */
export function LetterBlock({ text, values }: { text: string; values: Record<string, string> }) {
  return (
    <>
      {text.split(PIECES).map((piece, i) => {
        if (!PIECES.test(piece)) return <Fragment key={i}>{piece}</Fragment>
        const value = values[piece]?.trim()
        return value ? (
          <span key={i} className="rounded bg-chip-green-bg px-0.5 text-chip-green">{value}</span>
        ) : (
          <button
            key={i}
            type="button"
            onClick={() => goTo(piece)}
            className="mx-0.5 inline rounded border border-dashed border-chip-amber bg-chip-amber-bg px-1.5 font-sans text-[0.85em] font-semibold text-chip-amber hover:bg-chip-amber hover:text-white"
          >
            {blankLabel(piece)}
            <span className="sr-only"> (blank: fill it in)</span>
          </button>
        )
      })}
    </>
  )
}
