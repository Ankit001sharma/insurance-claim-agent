import type { LucideIcon } from 'lucide-react'
import type { Tone } from '../../lib/labels'
import { TONE_CLASS } from '../../lib/ui'

const SIZES = { sm: 'size-8 rounded-lg [&>svg]:size-4', md: 'size-10 rounded-xl [&>svg]:size-5' }

/** An icon on a tinted square. Decorative: the text next to it says what it means. */
export function IconBadge({ icon: Icon, tone = 'accent', size = 'md' }: { icon: LucideIcon; tone?: Tone; size?: keyof typeof SIZES }) {
  return (
    <span className={`flex shrink-0 items-center justify-center ${SIZES[size]} ${TONE_CLASS[tone]}`}>
      <Icon aria-hidden="true" strokeWidth={1.75} />
    </span>
  )
}
