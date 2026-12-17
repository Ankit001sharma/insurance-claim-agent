import { useState } from 'react'
import type { Assessment } from '../api/types'
import { DebateColumn } from './DebateColumn'
import { Panel } from './Panel'

/** Both sides' arguments; side by side on wide screens, tabs on phones. */
export function DebatePanel({ assessment }: { assessment: Assessment }) {
  const [tab, setTab] = useState<'patient' | 'insurer'>('patient')
  const debate = assessment.debate
  const columns = {
    patient: (
      <DebateColumn title="Policyholder's advocate" prefix="P" side={debate?.patient} reply={debate?.rebuttals?.insurer} replier="the insurer" />
    ),
    insurer: (
      <DebateColumn title="Insurer's counsel" prefix="I" side={debate?.insurer} reply={debate?.rebuttals?.patient} replier="the policyholder" />
    ),
  }
  if (!debate) {
    return (
      <Panel id="debate" title="Debate">
        <p className="text-sm text-muted">This assessment has no debate (it was made by a single agent).</p>
      </Panel>
    )
  }
  return (
    <Panel id="debate" title="Debate">
      <div role="tablist" aria-label="Side" className="mb-4 flex gap-2 md:hidden">
        {(['patient', 'insurer'] as const).map((side) => (
          <button
            key={side}
            type="button"
            role="tab"
            id={`tab-${side}`}
            aria-selected={tab === side}
            aria-controls={`tabpanel-${side}`}
            onClick={() => setTab(side)}
            className={`min-h-11 flex-1 rounded-lg border px-3 text-sm font-medium ${
              tab === side ? 'border-accent bg-chip-blue-bg text-chip-blue' : 'border-line'
            }`}
          >
            {side === 'patient' ? 'Policyholder' : 'Insurer'}
          </button>
        ))}
      </div>
      <div className="grid gap-6 md:grid-cols-2">
        {(['patient', 'insurer'] as const).map((side) => (
          <div key={side} id={`tabpanel-${side}`} role="tabpanel" aria-labelledby={`tab-${side}`} className={tab === side ? '' : 'hidden md:block'}>
            {columns[side]}
          </div>
        ))}
      </div>
    </Panel>
  )
}
