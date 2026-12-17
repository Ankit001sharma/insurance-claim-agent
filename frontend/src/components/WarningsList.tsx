import type { Lifecycle } from '../api/types'
import { RuleLink } from './RuleLink'

/** Warnings and assumptions under the deadlines (no panel of its own). */
export function WarningsList({ life }: { life: Lifecycle }) {
  const warnings = life.warnings ?? []
  const assumptions = life.assumptions ?? []
  return (
    <>
      {warnings.length > 0 && (
        <ul className="mt-4 flex flex-col gap-2" aria-label="Warnings">
          {warnings.map((w, i) => (
            <li key={i} className="rounded-lg bg-chip-amber-bg p-3 text-sm text-chip-amber">
              <p>{w.warning}</p>
              <RuleLink rule={w.rule} />
            </li>
          ))}
        </ul>
      )}
      {assumptions.length > 0 && (
        <>
          <h3 className="mt-4 text-sm font-semibold uppercase tracking-wide text-muted">Assumed</h3>
          <ul className="mt-1 list-disc pl-5 text-sm text-muted">
            {assumptions.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </>
      )}
    </>
  )
}
