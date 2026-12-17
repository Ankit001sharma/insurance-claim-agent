import type { ProgressRow } from '../api/types'
import { showTime } from '../lib/labels'
import { AgentBadge } from './AgentBadge'

/** One row per agent step: who, what they did, when. Used live and (Day 23) for the full log. */
export function StepList({ steps }: { steps: ProgressRow[] }) {
  return (
    <ol className="relative flex flex-col gap-3 border-l-2 border-line pl-5">
      {steps.map((step) => (
        <li key={step.seq} className="relative">
          <span className="absolute -left-[27px] top-1.5 size-3 rounded-full border-2 border-white bg-accent" aria-hidden="true" />
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <AgentBadge agent={step.agent} />
            <time dateTime={step.at} className="text-xs text-muted">
              {showTime(step.at)}
            </time>
          </div>
          <p className="mt-1 text-sm">{step.did}</p>
        </li>
      ))}
    </ol>
  )
}
