import { useState } from 'react'
import type { Assessment } from '../api/types'
import { DebateColumn } from './DebateColumn'
import { tabPanel } from '../lib/ui'
import { Panel } from './Panel'
import { Tabs } from './ui/Tabs'

/** Both sides' arguments; side by side on wide screens, tabs on phones. */
export function DebatePanel({ assessment }: { assessment: Assessment }) {
  const [tab, setTab] = useState<'patient' | 'insurer'>('patient')
  const debate = assessment.debate
  const columns = {
    patient: <DebateColumn side="patient" prefix="P" points={debate?.patient} reply={debate?.rebuttals?.insurer} />,
    insurer: <DebateColumn side="insurer" prefix="I" points={debate?.insurer} reply={debate?.rebuttals?.patient} />,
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
      <Tabs
        id="debate"
        label="Side"
        className="mb-4 md:hidden"
        value={tab}
        onChange={setTab}
        tabs={[
          { key: 'patient', label: 'Policyholder' },
          { key: 'insurer', label: 'Insurer' },
        ]}
      />
      <div className="grid gap-6 md:grid-cols-2">
        {(['patient', 'insurer'] as const).map((side) => (
          <div key={side} {...tabPanel('debate', side)} className={tab === side ? '' : 'hidden md:block'}>
            {columns[side]}
          </div>
        ))}
      </div>
    </Panel>
  )
}
