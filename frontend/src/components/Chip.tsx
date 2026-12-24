import type { ReactNode } from 'react'
import type { Tone } from '../lib/labels'
import { TONE_CLASS } from '../lib/ui'

export function Chip({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold leading-none ${TONE_CLASS[tone]}`}>
      {children}
    </span>
  )
}
