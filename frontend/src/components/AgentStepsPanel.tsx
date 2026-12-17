import type { ProgressRow } from '../api/types'
import { Panel } from './Panel'
import { StepList } from './StepList'

export function AgentStepsPanel({ steps, traceUrl }: { steps: ProgressRow[]; traceUrl?: string | null }) {
  const link = traceUrl ? (
    <a href={traceUrl} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center text-sm font-medium text-accent underline">
      Open trace in Langfuse
    </a>
  ) : null
  return (
    <Panel id="agents" title="What the agents did" aside={link}>
      {steps.length === 0 ? <p className="text-sm text-muted">No steps were recorded.</p> : <StepList steps={steps} />}
    </Panel>
  )
}
