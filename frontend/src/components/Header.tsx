import { Menu } from 'lucide-react'
import { Brand } from './Brand'

/** Phone-only top bar: the product mark and the menu button. On wider screens the sidebar carries the mark. */
export function Header({ menuOpen, onMenu }: { menuOpen: boolean; onMenu: () => void }) {
  return (
    <header className="on-navy flex h-14 shrink-0 items-center justify-between bg-sidebar px-4 md:hidden">
      <Brand />
      <button
        type="button"
        onClick={onMenu}
        aria-expanded={menuOpen}
        aria-controls="phone-menu"
        aria-haspopup="dialog"
        className="flex min-h-11 min-w-11 items-center justify-center rounded-lg text-white hover:bg-white/10"
      >
        <span className="sr-only">Open menu</span>
        <Menu aria-hidden="true" className="size-6" />
      </button>
    </header>
  )
}
