import { initials } from '../lib/cases'
import type { Tone } from '../lib/labels'
import { TONE_CLASS } from '../lib/ui'

// Not accent, rose (the insurer's counsel) or red/amber (urgency), so the avatar never reads as a status.
const TONES: Tone[] = ['blue', 'green', 'grey']

/** Insurer's initials on a tint picked from the name, so the same insurer always gets the same colour. */
export function InsurerAvatar({ name }: { name: string }) {
  const hash = [...name].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) >>> 0, 7)
  return (
    <span aria-hidden="true" className={`flex size-9 shrink-0 items-center justify-center rounded-full text-xs font-bold ${TONE_CLASS[TONES[hash % TONES.length]]}`}>
      {initials(name)}
    </span>
  )
}
