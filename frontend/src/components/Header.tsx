import { Link } from 'react-router-dom'
import { ShieldIcon } from './ShieldIcon'

export function Header({ menuOpen, onMenu }: { menuOpen: boolean; onMenu: () => void }) {
  return (
    <header className="flex h-14 shrink-0 items-center justify-between border-b border-line bg-white px-4">
      <Link to="/cases" className="flex min-h-11 items-center gap-2 text-accent">
        <ShieldIcon />
        <span className="font-display text-lg font-bold text-ink">Claim Fighter</span>
      </Link>
      <button
        type="button"
        onClick={onMenu}
        aria-expanded={menuOpen}
        aria-controls="phone-menu"
        className="flex min-h-11 min-w-11 items-center justify-center rounded-lg border border-line md:hidden"
      >
        <span className="sr-only">{menuOpen ? 'Close menu' : 'Open menu'}</span>
        <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
          {menuOpen ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
        </svg>
      </button>
    </header>
  )
}
