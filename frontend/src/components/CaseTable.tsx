import type { MouseEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import type { CaseSummary } from '../api/types'
import { shorten, urgency, URGENCY_EDGE } from '../lib/cases'
import { stageLabel } from '../lib/labels'
import { Chip } from './Chip'
import { DeadlineText } from './DeadlineText'
import { DecisionChip } from './DecisionChip'
import { InsurerAvatar } from './InsurerAvatar'
import { UrgencyMark } from './UrgencyMark'

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

/** Cases as a table (wide screens). The whole row opens the case; the case link is the keyboard way in. */
export function CaseTable({ cases }: { cases: CaseSummary[] }) {
  const navigate = useNavigate()
  function open(e: MouseEvent, id: string) {
    if ((e.target as HTMLElement).closest('a, button') || window.getSelection()?.toString()) return
    navigate(`/cases/${id}`)
  }
  return (
    <div className="overflow-hidden rounded-card bg-white shadow-card">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line text-xs text-muted">
          <tr>
            <th scope="col" className="px-5 py-3 font-semibold">Case</th>
            <th scope="col" className="px-4 py-3 font-semibold">Rejection reason</th>
            <th scope="col" className="px-4 py-3 font-semibold">Decision</th>
            <th scope="col" className="px-4 py-3 font-semibold">Stage</th>
            <th scope="col" className="px-4 py-3 font-semibold">Next deadline</th>
          </tr>
        </thead>
        <tbody>
          {cases.map((c) => {
            const level = urgency(c.next_deadline)
            return (
              <tr key={c.id} onClick={(e) => open(e, c.id)} className="cursor-pointer border-b border-line align-top transition-colors last:border-0 hover:bg-page">
                <td className={`px-5 py-4 ${level ? URGENCY_EDGE[level] : ''}`}>
                  <div className="flex items-start gap-3">
                    <InsurerAvatar name={c.insurer} />
                    <Link to={`/cases/${c.id}`} className="group/link min-w-0 rounded">
                      <span className="block font-semibold text-ink group-hover/link:text-accent-strong group-hover/link:underline">{c.insurer}</span>
                      <span className="block text-xs text-muted">{c.id}{c.client && ` · ${c.client.name}`}</span>
                    </Link>
                  </div>
                </td>
                <td className="max-w-xs px-4 py-4 text-muted" title={c.rejection_reason}>
                  {shorten(c.rejection_reason)}
                </td>
                <td className="px-4 py-4">
                  <DecisionChip jobStatus={c.job_status} decision={c.decision} />
                </td>
                <td className="px-4 py-4">
                  <p>{stageLabel(c.stage)}</p>
                  {c.approvals_pending > 0 && (
                    <p className="mt-1.5">
                      <Chip tone="amber">{plural(c.approvals_pending, 'draft')} to approve</Chip>
                    </p>
                  )}
                </td>
                <td className="px-4 py-4">
                  <div className="flex gap-2">
                    <UrgencyMark level={level} />
                    <DeadlineText deadline={c.next_deadline} />
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
