import type { Scan } from '../api/types'

const norm = (s: string) => s.toLowerCase().split(/\s+/).filter(Boolean).join(' ')

/** Where a quote stands in a scanned page's picture. The quote is whole lines of the text, and each line has
 *  one box. Returns [left, top, right, bottom] as parts of the page (0 to 1), or null. */
export function quoteBox(text: string, scan: Scan, quote: string): [number, number, number, number] | null {
  const lines = text.split('\n').map(norm)
  const wanted = norm(quote)
  if (!wanted || lines.length !== scan.boxes.length) return null
  for (let from = 0; from < lines.length; from++) {
    let joined = ''
    for (let to = from; to < lines.length && joined.length < wanted.length; to++) {
      joined = joined ? `${joined} ${lines[to]}` : lines[to]
      if (joined !== wanted) continue
      const boxes = scan.boxes.slice(from, to + 1)
      return [
        Math.min(...boxes.map((b) => b[0])),
        Math.min(...boxes.map((b) => b[1])),
        Math.max(...boxes.map((b) => b[2])),
        Math.max(...boxes.map((b) => b[3])),
      ]
    }
  }
  return null
}
