import type { CaseDetail } from '../api/types'
import { showRupees, stageLabel } from '../lib/labels'
import { DeadlineText } from './DeadlineText'
import { SummaryCard } from './SummaryCard'

type Assessment = { decision?: string; confidence?: string; summary?: string }

/** The basic case page once assessed. The full workspace (evidence, debate, sources) comes on Day 23. */
export function CaseOverview({ item }: { item: CaseDetail }) {
  const assessment = (item.assessment ?? {}) as Assessment
  const facts = item.case_input.facts as { amount_claimed_inr?: number | null } | undefined
  const decision = assessment.decision === 'contest' ? 'Contest' : assessment.decision === 'accept' ? 'Likely valid' : '—'
  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <SummaryCard label="Decision">
          <p className="font-semibold">{decision}</p>
          {assessment.confidence && <p className="text-sm text-muted">Confidence: {assessment.confidence}</p>}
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
      <section className="rounded-card border border-line bg-white p-4 md:p-6">
        <h2 className="text-lg font-semibold">What the team found</h2>
        <p className="mt-2 max-w-prose">{assessment.summary ?? 'No summary was given.'}</p>
        <p className="mt-3 text-sm text-muted">Stage: {stageLabel(item.lifecycle?.stage)}</p>
        <p className="mt-3 text-sm text-muted">The full workspace (evidence, debate, sources) comes on Day 23.</p>
      </section>
    </div>
  )
}
