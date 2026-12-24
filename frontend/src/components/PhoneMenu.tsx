import { X } from 'lucide-react'
import { useEffect, useRef, type MouseEvent } from 'react'
import { SideNav } from './SideNav'

type Props = { open: boolean; onClose: () => void }

/** Phone menu: the sidebar sliding in from the left as a modal dialog.
 *  The browser's modal dialog keeps the page behind it inert and closes on Esc; the close button gets focus
 *  when it opens, and the browser puts focus back on the menu button when it closes. */
export function PhoneMenu({ open, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const close = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    const d = dialog.current
    if (!d) return
    if (open && !d.open) {
      d.showModal()
      close.current?.focus()
    } else if (!open && d.open) {
      d.close()
    }
  }, [open])

  // Hidden from 768px up (md), so close it there; a hidden modal dialog would leave the page inert.
  useEffect(() => {
    if (!open) return
    const wide = window.matchMedia('(min-width: 48rem)')
    const onChange = () => wide.matches && onClose()
    onChange()
    wide.addEventListener('change', onChange)
    return () => wide.removeEventListener('change', onChange)
  }, [open, onClose])

  // The panel fills the dialog, so a click whose target is the dialog itself landed on the backdrop.
  function onClick(e: MouseEvent<HTMLDialogElement>) {
    if (e.target === e.currentTarget) onClose()
  }

  return (
    <dialog
      ref={dialog}
      id="phone-menu"
      aria-label="Menu"
      onClose={onClose}
      onClick={onClick}
      className="fixed inset-y-0 left-0 m-0 h-full max-h-none w-72 max-w-[85vw] bg-sidebar p-0 transition-transform duration-200 ease-out backdrop:bg-ink/50 starting:open:-translate-x-full motion-reduce:transition-none md:hidden"
    >
      <div className="relative h-full">
        <button
          ref={close}
          type="button"
          onClick={onClose}
          className="on-navy absolute top-4 right-3 z-10 flex min-h-11 min-w-11 items-center justify-center rounded-lg text-white hover:bg-white/10"
        >
          <span className="sr-only">Close menu</span>
          <X aria-hidden="true" className="size-6" />
        </button>
        <SideNav onNavigate={onClose} />
      </div>
    </dialog>
  )
}
