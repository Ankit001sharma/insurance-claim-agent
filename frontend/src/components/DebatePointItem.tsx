import type { DebatePoint, Rebuttal } from '../api/types'
import { useVocab } from '../lib/useVocab'
import { Chip } from './Chip'
import { CitationChip } from './CitationChip'

type Props = { label: string; point: DebatePoint; number: number; reply?: Rebuttal | null; replier: string }

/** One argument, with the other side's answer to it (or that they conceded it). */
export function DebatePointItem({ label, point, number, reply, replier }: Props) {
  const vocab = useVocab()
  const conceded = reply?.concedes?.includes(number)
  const answers = (reply?.answers ?? []).filter((a) => a.to === number)
  return (
    <li className="rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-display font-bold text-muted">{label}</span>
        <span className="text-sm font-medium">{vocab.ground(point.ground)}</span>
      </div>
      <p className="mt-1 text-sm">{point.claim}</p>
      <div className="mt-2">
        <CitationChip citation={point.citation} />
      </div>
      <div className="mt-3 border-t border-dashed border-line pt-2 text-sm">
        {conceded ? (
          <Chip tone="green">Conceded by {replier}</Chip>
        ) : answers.length > 0 ? (
          answers.map((a, i) => (
            <div key={i} className="flex flex-col gap-1">
              <p>
                <span className="font-medium">{replier.charAt(0).toUpperCase() + replier.slice(1)} replies:</span> {a.response}
              </p>
              {a.citation && <CitationChip citation={a.citation} />}
              {a.unsupported_quote && <span className="text-xs text-chip-amber">Its quote could not be found, so it was left out.</span>}
            </div>
          ))
        ) : (
          <p className="text-muted">No reply from {replier}.</p>
        )}
      </div>
    </li>
  )
}
