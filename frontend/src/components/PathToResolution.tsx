import type { Lifecycle } from '../api/types'
import { pathSteps, type StepState } from '../lib/path'
import { stageLabel } from '../lib/labels'
import { Panel } from './Panel'

const DOT: Record<StepState, string> = {
  done: 'bg-chip-green text-white',
  current: 'bg-accent text-white ring-4 ring-chip-blue-bg',
  upcoming: 'bg-white border-2 border-line text-muted',
  optional: 'bg-white border-2 border-dashed border-line text-muted',
  not_needed: 'bg-chip-grey-bg text-muted',
}
const NOTE: Record<StepState, string> = { done: 'Done', current: 'Now', upcoming: '', optional: 'Optional', not_needed: 'Not needed' }

export function PathToResolution({ life }: { life: Lifecycle }) {
  const steps = pathSteps((life.events ?? []).map((e) => String(e.kind)), life.stage)
  return (
    <Panel id="path" title="Path to resolution">
      <p className="mb-3 text-sm text-muted">Now: {stageLabel(life.stage)}</p>
      <ol className="flex flex-col gap-3">
        {steps.map((s, i) => (
          <li key={s.key} className="flex items-center gap-3" aria-current={s.state === 'current' ? 'step' : undefined}>
            <span className={`flex size-7 shrink-0 items-center justify-center rounded-full text-xs font-bold ${DOT[s.state]}`} aria-hidden="true">
              {s.state === 'done' ? '✓' : i + 1}
            </span>
            <span className={s.state === 'not_needed' ? 'text-muted line-through' : s.state === 'current' ? 'font-semibold' : ''}>{s.label}</span>
            {NOTE[s.state] && <span className="ml-auto text-xs text-muted">{NOTE[s.state]}</span>}
          </li>
        ))}
      </ol>
    </Panel>
  )
}
