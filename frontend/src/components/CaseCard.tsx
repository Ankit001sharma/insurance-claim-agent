import { Link } from 'react-router-dom'
import type { CaseSummary } from '../api/types'
import { shorten, urgency, URGENCY_EDGE } from '../lib/cases'
import { stageLabel } from '../lib/labels'
import { CARD } from '../lib/ui'
import { Chip } from './Chip'
import { DeadlineText } from './DeadlineText'
import { DecisionChip } from './DecisionChip'
import { InsurerAvatar } from './InsurerAvatar'
import { UrgencyMark } from './UrgencyMark'

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

/** One case as a card (phones). The whole card is the link. */
export function CaseCard({ item }: { item: CaseSummary }) {
  const level = urgency(item.next_deadline)
  return (
    <Link to={`/cases/${item.id}`} className={`block p-4 transition-shadow hover:shadow-raised ${CARD} ${level ? URGENCY_EDGE[level] : ''}`}>
      <div className="flex items-start gap-3">
        <InsurerAvatar name={item.insurer} />
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-ink">{item.insurer}</p>
          <p className="break-words text-xs text-muted">{item.id}{item.client && ` · ${item.client.name}`}</p>
        </div>
        <DecisionChip jobStatus={item.job_status} decision={item.decision} />
      </div>
      <p className="mt-3 text-sm text-muted">{shorten(item.rejection_reason, 90)}</p>
      <dl className="mt-3 grid grid-cols-2 gap-3 border-t border-line pt-3 text-sm">
        <div>
          <dt className="text-xs text-muted">Stage</dt>
          <dd>{stageLabel(item.stage)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Next deadline</dt>
          <dd className="flex gap-1.5">
            <UrgencyMark level={level} />
            <DeadlineText deadline={item.next_deadline} />
          </dd>
        </div>
      </dl>
      {item.approvals_pending > 0 && (
        <p className="mt-3">
          <Chip tone="amber">{plural(item.approvals_pending, 'draft')} to approve</Chip>
        </p>
      )}
    </Link>
  )
}
