import type { ReactNode } from 'react'
import type { Tone } from '../lib/labels'

const TONES: Record<Tone, string> = {
  accent: 'bg-accent-tint text-accent-strong',
  blue: 'bg-chip-blue-bg text-chip-blue',
  rose: 'bg-chip-rose-bg text-chip-rose',
  amber: 'bg-chip-amber-bg text-chip-amber',
  red: 'bg-chip-red-bg text-chip-red',
  green: 'bg-chip-green-bg text-chip-green',
  grey: 'bg-chip-grey-bg text-chip-grey',
}

export function Chip({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold leading-none ${TONES[tone]}`}>
      {children}
    </span>
  )
}
