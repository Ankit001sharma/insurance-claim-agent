import type { Assessment } from '../api/types'
import { useVocab } from '../lib/useVocab'
import { DecisionItem } from './DecisionItem'
import { Panel } from './Panel'

export function DecisionPanel({ assessment }: { assessment: Assessment }) {
  const vocab = useVocab()
  const checks = new Map((assessment.verification?.checks ?? []).map((c) => [c.item, c]))
  const grounds = assessment.grounds ?? []
  const rules = assessment.rules ?? []
  const problems = assessment.unresolved_problems ?? []
  return (
    <Panel id="decision" title="Decision">
      <p className="max-w-prose">{assessment.summary ?? 'No summary was given.'}</p>
      {problems.length > 0 && (
        <div role="note" className="mt-4 rounded-lg border border-chip-amber/30 bg-chip-amber-bg p-3 text-sm text-chip-amber">
          <p className="font-semibold">Problems the team could not fix</p>
          <ul className="mt-1 list-disc pl-5">
            {problems.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        </div>
      )}
      <h3 className="mt-5 text-sm font-semibold uppercase tracking-wide text-muted">Grounds</h3>
      {grounds.length === 0 ? (
        <p className="mt-2 text-sm text-muted">No grounds were given.</p>
      ) : (
        <ul>
          {grounds.map((g, i) => (
            <DecisionItem key={`g${i}`} name={vocab.ground(g.ground)} explanation={g.explanation} citation={g.citation} check={checks.get(`G${i + 1}`)} />
          ))}
        </ul>
      )}
      <h3 className="mt-5 text-sm font-semibold uppercase tracking-wide text-muted">Rules relied on</h3>
      {rules.length === 0 ? (
        <p className="mt-2 text-sm text-muted">No policy or regulation rules were cited.</p>
      ) : (
        <ul>
          {rules.map((r, i) => (
            <DecisionItem key={`r${i}`} name={vocab.policyRule(r.rule)} explanation={r.explanation} citation={r.citation} check={checks.get(`R${i + 1}`)} />
          ))}
        </ul>
      )}
    </Panel>
  )
}
