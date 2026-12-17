import type { CaseDetail } from '../api/types'
import { FACT_LABELS, showDate, showRupees } from '../lib/labels'
import { Panel } from './Panel'

function show(key: string, value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (key === 'admission' || key === 'discharge') return showDate(String(value))
  if (key === 'amount_claimed_inr') return showRupees(Number(value))
  return String(value)
}

/** The case as the user entered it. */
export function CaseFacts({ item }: { item: CaseDetail }) {
  const input = item.case_input as Record<string, unknown>
  const facts = (input.facts ?? {}) as Record<string, unknown>
  const rows: [string, string][] = [
    ['Insurer', show('', input.insurer)],
    ['Rejection letter dated', showDate(item.rejection_date)],
    ['Rejection reason', show('', input.rejection_reason_as_written)],
    ...Object.entries(FACT_LABELS).map(([k, label]): [string, string] => [label, show(k, facts[k])]),
    ['Insurer says', show('', input.insurer_argument)],
    ['Policyholder says', show('', input.complainant_argument)],
  ]
  return (
    <Panel id="facts" title="Case facts">
      <dl className="flex flex-col gap-2 text-sm">
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt className="text-xs text-muted">{label}</dt>
            <dd className="break-words">{value}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  )
}
