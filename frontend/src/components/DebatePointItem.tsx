import { CheckCircle2, CornerDownRight } from 'lucide-react'
import type { DebatePoint, Rebuttal } from '../api/types'
import { useVocab } from '../lib/useVocab'
import { CitationChip } from './CitationChip'
import { SIDE, type DebateSideKey } from '../lib/debate'

type Props = { label: string; point: DebatePoint; number: number; reply?: Rebuttal | null; side: DebateSideKey; replier: DebateSideKey }

const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/** One argument, with the other side's answer under it as a thread (or a clear "conceded"). */
export function DebatePointItem({ label, point, number, reply, side, replier }: Props) {
  const vocab = useVocab()
  const me = SIDE[side]
  const them = SIDE[replier]
  const conceded = reply?.concedes?.includes(number)
  const answers = (reply?.answers ?? []).filter((a) => a.to === number)
  return (
    <li className={`rounded-lg border border-line border-l-4 bg-white p-3 ${me.edge}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span className={`rounded px-1.5 py-0.5 font-display text-sm font-bold ${me.tint} ${me.text}`}>{label}</span>
        <span className="text-sm font-medium">{vocab.ground(point.ground)}</span>
      </div>
      <p className="mt-1.5 text-sm">{point.claim}</p>
      <div className="mt-2">
        <CitationChip citation={point.citation} />
      </div>
      {conceded ? (
        <p className="mt-3 flex items-center gap-2 rounded-lg bg-chip-green-bg px-3 py-2 text-sm font-semibold text-chip-green">
          <CheckCircle2 aria-hidden="true" className="size-4 shrink-0" />
          Conceded by {them.short}
        </p>
      ) : (
        <div className={`mt-3 ml-2 border-l-2 pl-3 text-sm ${them.edge}`}>
          {answers.length > 0 ? (
            answers.map((a, i) => (
              <div key={i} className="flex flex-col gap-1 py-1">
                <p className={`flex items-center gap-1.5 text-xs font-semibold ${them.text}`}>
                  <CornerDownRight aria-hidden="true" className="size-3.5" />
                  {capital(them.short)} replies
                </p>
                <p>{a.response}</p>
                {a.citation && (
                  <div>
                    <CitationChip citation={a.citation} />
                  </div>
                )}
                {a.unsupported_quote && <span className="text-xs text-chip-amber">Its quote could not be found, so it was left out.</span>}
              </div>
            ))
          ) : (
            <p className="py-1 text-muted">No reply from {them.short}.</p>
          )}
        </div>
      )}
    </li>
  )
}
