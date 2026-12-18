import { useEffect, useRef } from 'react'
import { findQuote } from '../lib/highlight'
import { Highlighted } from './Highlighted'

/** A passage with the quote marked, scrolled so the first marked words are in view. */
export function SourceText({ text, quote, scroll = true }: { text: string; quote: string; scroll?: boolean }) {
  const ranges = findQuote(text, quote)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (scroll) box.current?.querySelector('mark')?.scrollIntoView({ block: 'center' })
  }, [text, quote, scroll])
  return (
    <>
      {quote && ranges.length === 0 && (
        <p role="alert" className="mb-3 rounded-lg bg-chip-red-bg p-3 text-sm text-chip-red">
          The quoted words were not found in this text.
        </p>
      )}
      <div ref={box} className="whitespace-pre-wrap rounded-lg border border-line bg-page p-3 text-sm leading-relaxed">
        <Highlighted text={text} ranges={ranges} />
      </div>
    </>
  )
}
