import type { FactCitation, FoundFact } from '../api/types'
import { showDate, showRupees } from '../lib/labels'
import { useSourceDrawer, type SourceDrawerApi } from '../lib/sourceDrawer'
import { CitationChip } from './CitationChip'
import { ScanLine } from './ScanLine'

function show(fact: FoundFact): string {
  if (['admission', 'discharge', 'rejection_date'].includes(fact.field)) return showDate(fact.value)
  if (fact.field === 'amount_claimed_inr') return showRupees(Number(fact.value))
  if (fact.field === 'hours_in_hospital') return `${fact.value} hours`
  if (fact.field === 'doctor_advised_admission') return 'Yes'
  return fact.value
}

function Compare({ citation: c, documents, scans }: { citation: FactCitation } & Pick<SourceDrawerApi, 'documents' | 'scans'>) {
  const page = documents[Number(c.source.slice(7)) - 1]?.pages.find((p) => p.page === c.page)
  const scan = scans[c.source]?.find((s) => s.page === c.page)
  return page && scan ? <ScanLine text={page.text} scan={scan} quote={c.quote} /> : null
}

/** Several treatments can come from one printed line: show that line once. */
function onePerLine(citations: FactCitation[]): FactCitation[] {
  const seen = new Set<string>()
  return citations.filter((c) => {
    const key = `${c.source}|${c.page}|${c.quote}`
    return !seen.has(key) && Boolean(seen.add(key))
  })
}

type Props = { label: string; facts: FoundFact[]; used?: FactCitation[]; onUse: (fact: FoundFact) => void }

/** Under a form field: what the papers say, the words it comes from, and a button to accept it. */
export function FoundFacts({ label, facts, used, onUse }: Props) {
  const { documents, scans } = useSourceDrawer()
  if (facts.length === 0) return null
  return (
    <div className="mt-2 rounded-lg border border-chip-blue-bg bg-chip-blue-bg/50 p-3 text-sm">
      {facts.length > 1 && <p className="mb-2 font-medium text-chip-amber">Your papers say different things. Choose the right one.</p>}
      <ul className="flex flex-col gap-3">
        {facts.map((fact) => (
          <li key={fact.value}>
            <div className="flex flex-wrap items-start justify-between gap-2">
              <p className="min-w-0 flex-1 basis-40 break-words font-medium">{show(fact)}</p>
              {used === fact.citations ? (
                <span className="inline-flex min-h-9 items-center font-semibold text-chip-green">✓ Used</span>
              ) : (
                <button
                  type="button"
                  onClick={() => onUse(fact)}
                  className="min-h-9 rounded-lg border border-accent bg-white px-3 font-semibold text-accent"
                >
                  Use this<span className="sr-only"> for {label}: {show(fact)}</span>
                </button>
              )}
            </div>
            {onePerLine(fact.citations).map((c) => (
              <div key={`${c.source}-${c.page}-${c.quote}`} className="mt-1">
                <q className="break-words text-muted">{c.quote}</q> <CitationChip citation={c} />
                <Compare citation={c} documents={documents} scans={scans} />
              </div>
            ))}
          </li>
        ))}
      </ul>
    </div>
  )
}
