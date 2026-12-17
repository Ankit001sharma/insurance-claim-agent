import type { Citation, VerifierCheck } from '../api/types'
import { CitationChip } from './CitationChip'
import { VerdictBadge } from './VerdictBadge'

type Props = { name: string; explanation?: string | null; citation?: Citation | null; check?: VerifierCheck }

export function DecisionItem({ name, explanation, citation, check }: Props) {
  return (
    <li className="flex flex-col gap-2 border-b border-line py-3 last:border-0">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p className="font-medium">{name}</p>
        <VerdictBadge check={check} />
      </div>
      {explanation && <p className="text-sm text-muted">{explanation}</p>}
      <div>
        <CitationChip citation={citation} />
      </div>
    </li>
  )
}
