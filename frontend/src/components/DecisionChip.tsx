import type { JobStatus } from '../api/types'
import { Chip } from './Chip'
import { Spinner } from './Spinner'

/** Contest = accent, Likely valid = grey, Assessing = amber with a spinner, Failed = red. */
export function DecisionChip({ jobStatus, decision }: { jobStatus: JobStatus; decision?: string | null }) {
  if (jobStatus === 'queued' || jobStatus === 'running') {
    return (
      <Chip tone="amber">
        <Spinner label="Assessing" /> Assessing
      </Chip>
    )
  }
  if (jobStatus === 'failed') return <Chip tone="red">Failed</Chip>
  if (decision === 'contest') return <Chip tone="accent">Contest</Chip>
  if (decision === 'accept') return <Chip tone="grey">Likely valid</Chip>
  return <Chip tone="grey">No decision</Chip>
}
