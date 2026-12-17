// Finds a quote in its source the way the backend checks it (backend/core/text.py::norm):
// lower-case, whitespace collapsed. A quote may join several pieces with " | ".
// Returns [start, end) ranges in the ORIGINAL text, so the words can be marked where they are.

export type Range = [number, number]

function normalised(text: string): { chars: string; at: number[] } {
  let chars = ''
  const at: number[] = []
  let pendingSpace = false
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]
    if (/\s/.test(ch)) {
      pendingSpace = chars.length > 0
      continue
    }
    if (pendingSpace) {
      chars += ' '
      at.push(i - 1)
      pendingSpace = false
    }
    const lower = ch.toLowerCase()
    for (const c of lower) {
      chars += c
      at.push(i)
    }
  }
  return { chars, at }
}

export function findQuote(text: string, quote: string): Range[] {
  const source = normalised(text)
  const ranges: Range[] = []
  for (const part of quote.split('|')) {
    const wanted = normalised(part).chars
    if (!wanted) continue
    const start = source.chars.indexOf(wanted)
    if (start < 0) continue
    const end = start + wanted.length - 1
    ranges.push([source.at[start], source.at[end] + 1])
  }
  return ranges.sort((a, b) => a[0] - b[0])
}
