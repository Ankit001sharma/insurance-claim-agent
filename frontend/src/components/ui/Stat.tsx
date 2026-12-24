import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { Tone } from '../../lib/labels'
import { CARD } from '../../lib/ui'
import { IconBadge } from './IconBadge'

type Props = { label: string; value: number; icon: LucideIcon; tone?: Tone; hint?: string; to?: string }

/** One overview number with its label. With `to`, the whole card is a link. Numbers come from the API. */
export function Stat({ label, value, icon, tone = 'accent', hint, to }: Props) {
  const body = (
    <>
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-medium text-muted">{label}</p>
        <IconBadge icon={icon} tone={value > 0 ? tone : 'grey'} size="sm" />
      </div>
      <p className="tabular mt-1 font-display text-3xl font-semibold text-ink">{value}</p>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </>
  )
  const cls = `block h-full p-5 ${CARD}`
  return to ? (
    <Link to={to} className={`${cls} transition-shadow hover:shadow-raised`}>{body}</Link>
  ) : (
    <div className={cls}>{body}</div>
  )
}
