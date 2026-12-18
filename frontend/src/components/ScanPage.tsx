import { useEffect, useRef } from 'react'
import type { Scan } from '../api/types'
import { quoteBox } from '../lib/scan'

/** The whole picture of a scanned page, with the quoted lines outlined. */
export function ScanPage({ text, scan, quote }: { text: string; scan: Scan; quote: string }) {
  const mark = useRef<HTMLDivElement>(null)
  const box = quoteBox(text, scan, quote)
  // Braces matter: scrollIntoView can return a promise, and React would take it for a clean-up function.
  const show = () => {
    mark.current?.scrollIntoView({ block: 'center' })
  }
  useEffect(show, [quote])
  return (
    <div className="relative mb-2 overflow-hidden rounded-lg border border-line">
      <img src={scan.image} alt={`Picture of page ${scan.page}`} onLoad={show} className="block w-full" />
      {box && (
        <div
          ref={mark}
          className="absolute rounded-sm border-2 border-accent bg-accent/10"
          style={{
            left: `${box[0] * 100 - 0.8}%`,
            top: `${box[1] * 100 - 0.4}%`,
            width: `${(box[2] - box[0]) * 100 + 1.6}%`,
            height: `${(box[3] - box[1]) * 100 + 0.8}%`,
          }}
        />
      )}
    </div>
  )
}
