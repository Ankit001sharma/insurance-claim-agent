import { Link } from 'react-router-dom'
import type { CaseSummary } from '../api/types'
import { shorten } from '../lib/cases'
import { stageLabel } from '../lib/labels'
import { DeadlineText } from './DeadlineText'
import { DecisionChip } from './DecisionChip'

export function CaseCard({ item }: { item: CaseSummary }) {
  return (
    <Link to={`/cases/${item.id}`} className="block rounded-card bg-white shadow-card p-4 transition-shadow hover:shadow-raised">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-semibold text-accent">{item.id}</p>
          <p className="text-sm">{item.insurer}</p>
        </div>
        <DecisionChip jobStatus={item.job_status} decision={item.decision} />
      </div>
      <p className="mt-2 text-sm text-muted">{shorten(item.rejection_reason, 90)}</p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
        <div>
          <dt className="text-xs text-muted">Stage</dt>
          <dd>{stageLabel(item.stage)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Next deadline</dt>
          <dd>
            <DeadlineText deadline={item.next_deadline} />
          </dd>
        </div>
      </dl>
      {item.approvals_pending > 0 && <p className="mt-2 text-xs text-chip-amber">{item.approvals_pending} draft to approve</p>}
    </Link>
  )
}
