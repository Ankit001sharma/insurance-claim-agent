import type { ProgressRow } from '../api/types'
import { agentIcon } from '../lib/agentIcons'
import { agentInfo, showTime } from '../lib/labels'
import { TONE_CLASS } from '../lib/ui'

/** One row per agent step, as a timeline: the agent's icon on the line, who, when, and what they did. */
export function StepList({ steps }: { steps: ProgressRow[] }) {
  return (
    <ol className="flex flex-col">
      {steps.map((step, i) => {
        const { name, tone } = agentInfo(step.agent)
        const Icon = agentIcon(step.agent)
        const last = i === steps.length - 1
        return (
          <li key={step.seq} className="relative flex gap-3 pb-4 last:pb-0">
            {!last && <span className="absolute top-8 bottom-0 left-[15px] w-0.5 bg-line" aria-hidden="true" />}
            <span className={`relative flex size-8 shrink-0 items-center justify-center rounded-full ring-4 ring-white ${TONE_CLASS[tone]}`} aria-hidden="true">
              <Icon className="size-4" strokeWidth={2} />
            </span>
            <div className="min-w-0 pt-1">
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                <p className="text-sm font-semibold">{name}</p>
                <time dateTime={step.at} className="text-xs text-muted">
                  {showTime(step.at)}
                </time>
              </div>
              <p className="mt-0.5 text-sm">{step.did}</p>
            </div>
          </li>
        )
      })}
    </ol>
  )
}
