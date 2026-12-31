import type { CaseDetail } from '../api/types'
import { FACT_LABELS, showDate, showDateTime, showRupees } from '../lib/labels'
import { CitationChip } from './CitationChip'
import { Panel } from './Panel'

function show(key: string, value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (key === 'admission' || key === 'discharge') return showDate(String(value))
  if (key === 'amount_claimed_inr') return showRupees(Number(value))
  return String(value)
}

/** The case as the user entered it, with the paper each accepted fact came from. */
export function CaseFacts({ item }: { item: CaseDetail }) {
  const input = item.case_input as Record<string, unknown>
  const facts = (input.facts ?? {}) as Record<string, unknown>
  const rows: [string, string, string][] = [
    ['patient_name', 'Patient (never shown to the AI model)', show('', input.patient_name)],
    ['insurer', 'Insurer', show('', input.insurer)],
    ['rejection_date', 'Rejection letter dated', showDate(item.rejection_date)],
    ['rejection_reason_as_written', 'Rejection reason', show('', input.rejection_reason_as_written)],
    ...Object.entries(FACT_LABELS).map(([k, label]): [string, string, string] => [k, label, show(k, facts[k])]),
    ['insurer_argument', 'Insurer says', show('', input.insurer_argument)],
    ['complainant_argument', 'Policyholder says', show('', input.complainant_argument)],
  ]
  return (
    <Panel id="facts" title="Case facts">
      <dl className="flex flex-col gap-2 text-sm">
        {rows.map(([field, label, value]) => (
          <div key={field}>
            <dt className="text-xs text-muted">{label}</dt>
            <dd className="break-words">
              {value}
              {item.fact_sources?.[field]?.filter((c, i, all) => all.findIndex((o) => o.source === c.source && o.page === c.page && o.quote === c.quote) === i).map((c) => (
                <span key={`${c.source}-${c.page}-${c.quote}`} className="mt-1 block"><CitationChip citation={c} /></span>
              ))}
            </dd>
          </div>
        ))}
        <div>
          <dt className="text-xs text-muted">Client's consent</dt>
          <dd className="break-words">
            {item.consent
              ? <>“{item.consent.sentence}” Ticked by {item.consent.advisor_name}, {showDateTime(item.consent.at)} (wording version {item.consent.version}).</>
              : 'Not recorded: this case was made before consent was asked for.'}
          </dd>
        </div>
      </dl>
    </Panel>
  )
}
