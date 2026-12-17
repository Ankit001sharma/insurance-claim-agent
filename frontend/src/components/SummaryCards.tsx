import type { CaseDetail } from '../api/types'
import { showRupees } from '../lib/labels'
import { DeadlineText } from './DeadlineText'
import { SummaryCard } from './SummaryCard'

/** Decision, amount, time in hospital (worked out by the backend) and next deadline. */
export function SummaryCards({ item }: { item: CaseDetail }) {
  const a = item.assessment
  const facts = item.case_input.facts as { amount_claimed_inr?: number | null } | undefined
  const decision = a?.decision === 'contest' ? 'Contest' : a?.decision === 'accept' ? 'Likely valid' : '—'
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <SummaryCard label="Decision">
        <p className="font-semibold">{decision}</p>
        {a?.confidence && <p className="text-sm text-muted">Confidence: {a.confidence}</p>}
      </SummaryCard>
      <SummaryCard label="Amount claimed">
        <p className="font-semibold">{showRupees(facts?.amount_claimed_inr)}</p>
      </SummaryCard>
      <SummaryCard label="Time in hospital">
        <p className="text-sm">{item.stay.text}</p>
      </SummaryCard>
      <SummaryCard label="Next deadline">
        <DeadlineText deadline={item.next_deadline} />
      </SummaryCard>
    </div>
  )
}
