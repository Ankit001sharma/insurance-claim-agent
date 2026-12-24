import type { DebateSide, Rebuttal } from '../api/types'
import { SIDE, type DebateSideKey } from '../lib/debate'
import { DebatePointItem } from './DebatePointItem'

type Props = { side: DebateSideKey; prefix: string; points?: DebateSide | null; reply?: Rebuttal | null }

export function DebateColumn({ side, prefix, points: data, reply }: Props) {
  const me = SIDE[side]
  const other: DebateSideKey = side === 'patient' ? 'insurer' : 'patient'
  const Icon = me.icon
  const points = data?.points ?? []
  return (
    <div className="flex flex-col gap-3">
      <h3 className={`flex items-center gap-2 rounded-lg px-3 py-2 font-semibold ${me.tint} ${me.text}`}>
        <Icon aria-hidden="true" className="size-4" strokeWidth={2} />
        {me.title}
      </h3>
      {points.length === 0 ? (
        <p className="text-sm text-muted">No points survived the quote check.</p>
      ) : (
        <ol className="flex flex-col gap-3">
          {points.map((p, i) => (
            <DebatePointItem key={i} label={`${prefix}${i + 1}`} point={p} number={i + 1} reply={reply} side={side} replier={other} />
          ))}
        </ol>
      )}
      {data?.weakness && (
        <p className="rounded-lg bg-chip-grey-bg p-3 text-sm">
          <span className="font-medium">Admitted weakness:</span> {data.weakness}
        </p>
      )}
    </div>
  )
}
