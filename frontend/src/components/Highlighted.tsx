import { Fragment } from 'react'
import type { Range } from '../lib/highlight'

/** Text with the given ranges marked. */
export function Highlighted({ text, ranges }: { text: string; ranges: Range[] }) {
  const parts = []
  let at = 0
  ranges.forEach(([start, end], i) => {
    if (start < at) return
    parts.push(<Fragment key={`t${i}`}>{text.slice(at, start)}</Fragment>)
    parts.push(
      <mark key={`m${i}`} data-quote className="rounded bg-chip-amber-bg px-0.5 font-medium text-ink ring-1 ring-chip-amber/40">
        {text.slice(start, end)}
      </mark>,
    )
    at = end
  })
  parts.push(<Fragment key="end">{text.slice(at)}</Fragment>)
  return <>{parts}</>
}
