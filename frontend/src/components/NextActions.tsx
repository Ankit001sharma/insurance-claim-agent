import { Link } from 'react-router-dom'
import type { Lifecycle } from '../api/types'
import { actionLabel, DRAFT_LABELS } from '../lib/labels'
import { Panel } from './Panel'
import { RuleLink } from './RuleLink'

/** The open actions (worked out by code) and the advisor's explanation of them. */
export function NextActions({ caseId, life }: { caseId: string; life: Lifecycle }) {
  const actions = life.actions ?? []
  const advice = life.advice
  const involves = new Map((advice?.options ?? []).map((o) => [o.action, o.what_it_involves]))
  return (
    <Panel id="next-actions" title="Next actions">
      {advice?.explanation ? <p className="mb-3 text-sm">{advice.explanation}</p> : life.recommendation && <p className="mb-3 text-sm">{life.recommendation}</p>}
      {actions.length === 0 ? (
        <p className="text-sm text-muted">Nothing to do now.</p>
      ) : (
        <ul className="flex flex-col gap-3">
          {actions.map((a, i) => {
            const recommended = advice?.recommendation?.action === a.action
            return (
              <li key={`${a.action}${i}`} className={`rounded-lg border p-3 ${recommended ? 'border-accent' : 'border-line'}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium">
                    {actionLabel(a.action)}
                    {a.draft && <span className="text-muted">: {DRAFT_LABELS[a.draft]}</span>}
                  </p>
                  {recommended && <span className="text-xs font-semibold text-accent-strong">Recommended</span>}
                </div>
                <p className="mt-1 text-sm text-muted">{involves.get(a.action) ?? a.why}</p>
                {recommended &&
                  advice?.recommendation?.reasons.map((r, j) => (
                    <p key={j} className="mt-1 text-sm">
                      Why: {r.text}
                    </p>
                  ))}
                <div className="mt-1 flex flex-wrap items-center gap-3">
                  {a.action === 'approve_draft' && a.draft ? (
                    <Link to={`/cases/${caseId}/drafts/${a.draft}`} className="inline-flex min-h-11 items-center text-sm font-semibold text-accent-strong underline">
                      Open the draft
                    </Link>
                  ) : (
                    <Link to={{ hash: 'record' }} className="inline-flex min-h-11 items-center text-sm font-semibold text-accent-strong underline">
                      Record it when done
                    </Link>
                  )}
                  <RuleLink rule={a.rule} />
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </Panel>
  )
}
