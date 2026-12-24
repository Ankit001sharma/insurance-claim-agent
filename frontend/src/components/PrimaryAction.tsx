import { Link } from 'react-router-dom'
import type { Lifecycle } from '../api/types'
import { actionLabel } from '../lib/labels'
import { buttonClass } from '../lib/ui'

const CLASS = buttonClass()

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
    <Link to={{ hash: first.action === 'review_assessment' ? 'decision' : 'record' }} className={CLASS}>
      {actionLabel(first.action)}
    </Link>
  )
}
