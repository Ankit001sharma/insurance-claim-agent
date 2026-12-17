import { useState } from 'react'
import type { VerifierCheck } from '../api/types'

const LOOK = {
  supports: { text: 'Verified', cls: 'bg-chip-green-bg text-chip-green' },
  partly: { text: 'Partly supported', cls: 'bg-chip-amber-bg text-chip-amber' },
  does_not_support: { text: 'Not supported', cls: 'bg-chip-red-bg text-chip-red' },
} as const

/** The verifier's verdict on one ground or rule; tap (or hover) for its reason. */
export function VerdictBadge({ check }: { check?: VerifierCheck }) {
  const [open, setOpen] = useState(false)
  if (!check) return <span className="text-xs text-muted">Not checked by the verifier</span>
  const look = LOOK[check.verdict]
  return (
    <span className="inline-flex flex-col items-start gap-1">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        title={check.reason ?? undefined}
        className={`min-h-8 rounded-full px-2.5 text-xs font-medium ${look.cls}`}
      >
        {look.text}
      </button>
      {open && <span className="text-xs text-muted">{check.reason || 'No reason given.'}</span>}
    </span>
  )
}
