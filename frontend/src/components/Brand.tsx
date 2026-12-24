import { Link } from 'react-router-dom'
import { ShieldIcon } from './ShieldIcon'

/** Product mark for the navy sidebar and the phone top bar: links to the cases list. */
export function Brand({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <Link to="/cases" onClick={onNavigate} className="flex min-h-11 items-center gap-3 rounded-lg">
      <span className="flex size-9 items-center justify-center rounded-[10px] bg-accent text-white">
        <ShieldIcon className="size-5" />
      </span>
      <span className="font-display text-lg font-semibold tracking-tight text-white">Claim Fighter</span>
    </Link>
  )
}
