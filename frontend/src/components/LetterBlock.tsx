import { Fragment } from 'react'

const PIECES = /(\[[A-Z][A-Z ]+\])/

/** One block of the letter: blanks still to fill are marked; filled ones show the typed value. */
export function LetterBlock({ text, values }: { text: string; values: Record<string, string> }) {
  return (
    <>
      {text.split(PIECES).map((piece, i) => {
        if (!PIECES.test(piece)) return <Fragment key={i}>{piece}</Fragment>
        const value = values[piece]?.trim()
        return value ? (
          <span key={i} className="rounded bg-chip-green-bg px-0.5">{value}</span>
        ) : (
          <mark key={i} className="rounded bg-chip-amber-bg px-0.5 font-medium text-chip-amber">{piece}</mark>
        )
      })}
    </>
  )
}
