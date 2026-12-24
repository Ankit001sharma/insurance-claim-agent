import { Building2, UserRound } from 'lucide-react'

export type DebateSideKey = 'patient' | 'insurer'

/** Colours and icons for the two sides: policyholder blue, insurer rose (as on the style board). */
export const SIDE = {
  patient: { title: "Policyholder's advocate", short: 'the policyholder', icon: UserRound, text: 'text-chip-blue', tint: 'bg-chip-blue-bg', edge: 'border-l-chip-blue' },
  insurer: { title: "Insurer's counsel", short: 'the insurer', icon: Building2, text: 'text-chip-rose', tint: 'bg-chip-rose-bg', edge: 'border-l-chip-rose' },
} as const
