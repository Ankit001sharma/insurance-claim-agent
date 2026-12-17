import type { Assessment, MedicalFinding } from '../api/types'
import { useVocab } from '../lib/useVocab'
import { CitationChip } from './CitationChip'
import { Panel } from './Panel'

const GROUPS: { source: MedicalFinding['source']; title: string; tone: string }[] = [
  { source: 'record', title: 'Proven by the records', tone: 'border-chip-green' },
  { source: 'insurer_claim', title: 'Only claimed by the insurer', tone: 'border-chip-red' },
  { source: 'patient_claim', title: 'Only claimed by the policyholder', tone: 'border-chip-blue' },
]

/** What the medical evidence agent found (facts only, no medical opinion). */
export function EvidencePanel({ assessment }: { assessment: Assessment }) {
  const vocab = useVocab()
  const findings = assessment.evidence?.medical?.findings ?? []
  const missing = assessment.evidence?.medical?.missing ?? []
  return (
    <Panel id="evidence" title="Evidence">
      <div className="flex flex-col gap-5">
        {GROUPS.map((group) => {
          const items = findings.filter((f) => f.source === group.source)
          return (
            <div key={group.source}>
              <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">{group.title}</h3>
              {items.length === 0 ? (
                <p className="mt-1 text-sm text-muted">Nothing.</p>
              ) : (
                <ul className="mt-2 flex flex-col gap-3">
                  {items.map((f, i) => (
                    <li key={i} className={`border-l-4 pl-3 ${group.tone}`}>
                      <p className="text-sm font-medium">{vocab.point(f.point)}</p>
                      {f.finding && <p className="text-sm">{f.finding}</p>}
                      <p className="mt-1 text-sm text-muted">“{f.quote}”</p>
                      <div className="mt-1">
                        <CitationChip citation={{ source: 'case', quote: f.quote }} />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )
        })}
        <div>
          <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">Not in the records at all</h3>
          {missing.length === 0 ? (
            <p className="mt-1 text-sm text-muted">Nothing noted as missing.</p>
          ) : (
            <ul className="mt-2 list-disc pl-5 text-sm">
              {missing.map((m) => (
                <li key={m}>{m}</li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </Panel>
  )
}
