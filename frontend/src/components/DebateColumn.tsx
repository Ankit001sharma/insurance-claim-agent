import type { DebateSide, Rebuttal } from '../api/types'
import { DebatePointItem } from './DebatePointItem'

type Props = { title: string; prefix: string; side?: DebateSide | null; reply?: Rebuttal | null; replier: string }

export function DebateColumn({ title, prefix, side, reply, replier }: Props) {
  const points = side?.points ?? []
  return (
    <div className="flex flex-col gap-3">
      <h3 className="font-semibold">{title}</h3>
      {points.length === 0 ? (
        <p className="text-sm text-muted">No points survived the quote check.</p>
      ) : (
        <ol className="flex flex-col gap-3">
          {points.map((p, i) => (
            <DebatePointItem key={i} label={`${prefix}${i + 1}`} point={p} number={i + 1} reply={reply} replier={replier} />
          ))}
        </ol>
      )}
      {side?.weakness && (
        <p className="rounded-lg bg-chip-grey-bg p-3 text-sm">
          <span className="font-medium">Admitted weakness:</span> {side.weakness}
        </p>
      )}
    </div>
  )
}
