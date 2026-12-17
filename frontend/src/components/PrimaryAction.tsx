import { Link } from 'react-router-dom'
import type { Lifecycle } from '../api/types'
import { actionLabel } from '../lib/labels'

const CLASS = 'inline-flex min-h-11 items-center rounded-lg bg-accent px-4 font-semibold text-white hover:bg-chip-blue'

/** The button for the first open action: a draft to review, or where to record the next step. */
export function PrimaryAction({ caseId, life }: { caseId: string; life: Lifecycle | null | undefined }) {
  const first = (life?.actions ?? [])[0]
  if (!first) return null
  if (first.action === 'approve_draft' && first.draft) {
    return (
      <Link to={`/cases/${caseId}/drafts/${first.draft}`} className={CLASS}>
        {actionLabel(first.action)}
      </Link>
    )
  }
  return (
    <a href={first.action === 'review_assessment' ? '#decision' : '#record'} className={CLASS}>
      {actionLabel(first.action)}
    </a>
  )
}
