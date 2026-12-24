import { Building2, FileCheck2, FileQuestion, UserRound, type LucideIcon } from 'lucide-react'
import type { Assessment, MedicalFinding } from '../api/types'
import type { Tone } from '../lib/labels'
import { useVocab } from '../lib/useVocab'
import { CitationChip } from './CitationChip'
import { Panel } from './Panel'
import { IconBadge } from './ui/IconBadge'

type Group = { source: MedicalFinding['source']; title: string; tone: Tone; edge: string; icon: LucideIcon }

const GROUPS: Group[] = [
  { source: 'record', title: 'Proven by the records', tone: 'green', edge: 'border-chip-green', icon: FileCheck2 },
  { source: 'insurer_claim', title: 'Only claimed by the insurer', tone: 'rose', edge: 'border-chip-rose', icon: Building2 },
  { source: 'patient_claim', title: 'Only claimed by the policyholder', tone: 'blue', edge: 'border-chip-blue', icon: UserRound },
]

function GroupHeader({ icon, tone, title, count }: { icon: LucideIcon; tone: Tone; title: string; count: number }) {
  return (
    <h3 className="flex items-center gap-2.5 text-sm font-semibold">
      <IconBadge icon={icon} tone={count > 0 ? tone : 'grey'} size="sm" />
      <span className="flex-1">{title}</span>
      <span className="tabular rounded-full bg-chip-grey-bg px-2 py-0.5 text-xs text-chip-grey">{count}</span>
    </h3>
  )
}

/** What the medical evidence agent found (facts only, no medical opinion), grouped by who it comes from. */
export function EvidencePanel({ assessment }: { assessment: Assessment }) {
  const vocab = useVocab()
  const findings = assessment.evidence?.medical?.findings ?? []
  const missing = assessment.evidence?.medical?.missing ?? []
  return (
    <Panel id="evidence" title="Evidence">
      <div className="grid gap-6 2xl:grid-cols-3">
        {GROUPS.map((group) => {
          const items = findings.filter((f) => f.source === group.source)
          return (
            <section key={group.source} aria-label={group.title} className="min-w-0">
              <GroupHeader icon={group.icon} tone={group.tone} title={group.title} count={items.length} />
              {items.length === 0 ? (
                <p className="mt-2 text-sm text-muted">Nothing.</p>
              ) : (
                <ul className="mt-3 flex flex-col gap-3">
                  {items.map((f, i) => (
                    <li key={i} className={`border-l-4 pl-3 ${group.edge}`}>
                      <p className="text-sm font-medium">{vocab.point(f.point)}</p>
                      {f.finding && <p className="text-sm">{f.finding}</p>}
                      <blockquote className="mt-1 font-serif text-[15px] italic text-muted">“{f.quote}”</blockquote>
                      <div className="mt-1.5">
                        <CitationChip citation={{ source: 'case', quote: f.quote }} />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )
        })}
      </div>
      <section aria-label="Not in the records at all" className="mt-6 border-t border-line pt-5">
        <GroupHeader icon={FileQuestion} tone="amber" title="Not in the records at all" count={missing.length} />
        {missing.length === 0 ? (
          <p className="mt-2 text-sm text-muted">Nothing noted as missing.</p>
        ) : (
          <ul className="mt-3 list-disc pl-5 text-sm">
            {missing.map((m) => (
              <li key={m}>{m}</li>
            ))}
          </ul>
        )}
      </section>
    </Panel>
  )
}
