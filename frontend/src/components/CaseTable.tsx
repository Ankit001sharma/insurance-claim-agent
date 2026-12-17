import { Link } from 'react-router-dom'
import type { CaseSummary } from '../api/types'
import { shorten } from '../lib/cases'
import { stageLabel } from '../lib/labels'
import { DeadlineText } from './DeadlineText'
import { DecisionChip } from './DecisionChip'

export function CaseTable({ cases }: { cases: CaseSummary[] }) {
  return (
    <div className="overflow-hidden rounded-card border border-line bg-white">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line bg-page text-xs uppercase tracking-wide text-muted">
          <tr>
            <th scope="col" className="px-4 py-3 font-semibold">Case</th>
            <th scope="col" className="px-4 py-3 font-semibold">Insurer</th>
            <th scope="col" className="px-4 py-3 font-semibold">Rejection reason</th>
            <th scope="col" className="px-4 py-3 font-semibold">Decision</th>
            <th scope="col" className="px-4 py-3 font-semibold">Stage</th>
            <th scope="col" className="px-4 py-3 font-semibold">Next deadline</th>
          </tr>
        </thead>
        <tbody>
          {cases.map((c) => (
            <tr key={c.id} className="border-b border-line last:border-0 hover:bg-page">
              <td className="px-4 py-3">
                <Link to={`/cases/${c.id}`} className="font-semibold text-accent hover:underline">
                  {c.id}
                </Link>
                {c.approvals_pending > 0 && (
                  <span className="block text-xs text-chip-amber">{c.approvals_pending} draft to approve</span>
                )}
              </td>
              <td className="px-4 py-3">{c.insurer}</td>
              <td className="px-4 py-3 text-muted" title={c.rejection_reason}>
                {shorten(c.rejection_reason)}
              </td>
              <td className="px-4 py-3">
                <DecisionChip jobStatus={c.job_status} decision={c.decision} />
              </td>
              <td className="px-4 py-3">{stageLabel(c.stage)}</td>
              <td className="px-4 py-3">
                <DeadlineText deadline={c.next_deadline} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
