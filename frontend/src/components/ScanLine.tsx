import { useState } from 'react'
import type { Scan } from '../api/types'
import { quoteBox } from '../lib/scan'

/** The piece of the scanned picture a quote was read from, so the user can compare the two. */
export function ScanLine({ text, scan, quote }: { text: string; scan: Scan; quote: string }) {
  const [shape, setShape] = useState(1.4)      // the page's height for a width of 1, once the picture has loaded
  const box = quoteBox(text, scan, quote)
  if (!box) return null
  const left = Math.max(box[0] - 0.015, 0)
  const top = Math.max(box[1] - 0.006, 0)
  const width = Math.min(box[2] + 0.015, 1) - left
  const height = Math.min(box[3] + 0.006, 1) - top
  return (
    <figure className="my-2">
      <figcaption className="text-xs text-chip-amber">Read from a picture, so it may have mistakes. Compare:</figcaption>
      <div
        className="relative mt-1 max-w-xl overflow-hidden rounded bg-white"
        style={{ aspectRatio: `${width} / ${height * shape}` }}
      >
        <img
          src={scan.image}
          alt={`The line in the picture that was read as: ${quote}`}
          onLoad={(e) => setShape(e.currentTarget.naturalHeight / e.currentTarget.naturalWidth)}
          className="absolute top-0 left-0 max-w-none"
          // Moved by parts of its own size: offsets in parts of this small box would magnify every pixel of error.
          style={{ width: `${100 / width}%`, transform: `translate(${-100 * left}%, ${-100 * top}%)` }}
        />
      </div>
    </figure>
  )
}
