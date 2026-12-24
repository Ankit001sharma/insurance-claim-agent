import { Scale, ShieldCheck } from 'lucide-react'
import type { CaseDetail } from '../api/types'
import { urgency } from '../lib/cases'
import { showRupees } from '../lib/labels'
import { CARD } from '../lib/ui'
import { Chip } from './Chip'
import { DeadlineText } from './DeadlineText'
import { PrimaryAction } from './PrimaryAction'
import { UrgencyMark } from './UrgencyMark'
import { IconBadge } from './ui/IconBadge'

/** The team's verdict, large: contest or "looks valid", the summary, the next step and the key numbers.
 *  Amount, time in hospital and the deadline come from the API (worked out by code, not the model). */
export function VerdictHero({ item }: { item: CaseDetail }) {
  const a = item.assessment
  const contest = a?.decision === 'contest'
  const valid = a?.decision === 'accept'
  const facts = item.case_input.facts as { amount_claimed_inr?: number | null } | undefined
  const verdict = contest ? 'Worth contesting' : valid ? 'This rejection looks valid' : 'No decision was given'
  return (
    <section aria-labelledby="verdict-title" className={`overflow-hidden ${CARD}`}>
      <div className={`h-1.5 ${contest ? 'bg-accent' : 'bg-chip-grey'}`} aria-hidden="true" />
      <div className="flex flex-col gap-5 p-5 md:flex-row md:items-start md:justify-between md:p-7">
        <div className="flex min-w-0 gap-4">
          <span className="hidden sm:block">
            <IconBadge icon={contest ? Scale : ShieldCheck} tone={contest ? 'accent' : 'grey'} />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-medium text-muted">The team's decision</p>
            <h2 id="verdict-title" className={`mt-0.5 text-2xl font-semibold md:text-3xl ${contest ? 'text-accent-strong' : 'text-ink'}`}>
              {verdict}
            </h2>
            {a?.confidence && (
              <p className="mt-2">
                <Chip tone={contest ? 'accent' : 'grey'}>Confidence: {a.confidence}</Chip>
              </p>
            )}
            <p className="mt-3 max-w-prose">{a?.summary ?? 'No summary was given.'}</p>
          </div>
        </div>
        <div className="shrink-0">
          <PrimaryAction caseId={item.id} life={item.lifecycle} />
        </div>
      </div>
      <dl className="grid border-t border-line sm:grid-cols-3 sm:divide-x sm:divide-line">
        <div className="px-5 py-4 md:px-7">
          <dt className="text-xs font-medium text-muted">Amount claimed</dt>
          <dd className="tabular mt-1 text-lg font-semibold">{showRupees(facts?.amount_claimed_inr)}</dd>
        </div>
        <div className="border-t border-line px-5 py-4 sm:border-t-0 md:px-7">
          <dt className="text-xs font-medium text-muted">Time in hospital</dt>
          <dd className="mt-1 text-sm">{item.stay.text}</dd>
        </div>
        <div className="border-t border-line px-5 py-4 sm:border-t-0 md:px-7">
          <dt className="text-xs font-medium text-muted">Next deadline</dt>
          <dd className="mt-1 flex gap-1.5 text-sm">
            <UrgencyMark level={urgency(item.next_deadline)} />
            <DeadlineText deadline={item.next_deadline} />
          </dd>
        </div>
      </dl>
    </section>
  )
}
