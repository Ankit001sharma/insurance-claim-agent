import type { CaseSummary } from '../api/types'
import { CaseCard } from './CaseCard'
import { CaseTable } from './CaseTable'

/** Cases as a table on wide screens and as cards on phones. */
export function CaseList({ cases }: { cases: CaseSummary[] }) {
  return (
    <>
      <div className="hidden md:block">
        <CaseTable cases={cases} />
      </div>
      <ul className="flex flex-col gap-3 md:hidden">
        {cases.map((c) => (
          <li key={c.id}>
            <CaseCard item={c} />
          </li>
        ))}
      </ul>
    </>
  )
}
