import { useCallback, useState } from 'react'
import { Outlet } from 'react-router-dom'
import { Header } from './Header'
import { NoticeBar } from './NoticeBar'
import { PhoneMenu } from './PhoneMenu'
import { SideNav } from './SideNav'

/** Navy sidebar (a top bar and slide-over menu on phones), the page, and the "not legal advice" line under it. */
export function Layout() {
  const [menuOpen, setMenuOpen] = useState(false)
  const closeMenu = useCallback(() => setMenuOpen(false), [])
  return (
    <div className="flex h-full">
      <a
        href="#main"
        className="sr-only z-50 rounded-lg bg-white px-4 py-2 font-semibold text-ink shadow-raised focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Skip to content
      </a>
      <aside className="hidden w-64 shrink-0 md:block">
        <SideNav />
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <Header menuOpen={menuOpen} onMenu={() => setMenuOpen(true)} />
        <main id="main" tabIndex={-1} className="relative min-w-0 flex-1 overflow-y-auto focus:outline-none">
          <div className="mx-auto flex min-h-full max-w-6xl flex-col p-4 md:px-10 md:py-8">
            <div className="flex-1">
              <Outlet />
            </div>
            <NoticeBar />
          </div>
        </main>
      </div>
      <PhoneMenu open={menuOpen} onClose={closeMenu} />
    </div>
  )
}
