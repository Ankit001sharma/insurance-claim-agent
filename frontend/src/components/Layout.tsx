import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import { Header } from './Header'
import { NoticeBar } from './NoticeBar'
import { SideNav } from './SideNav'

/** Header, left nav (a menu button on phones), the page, and the "not legal advice" notice. */
export function Layout() {
  const [menuOpen, setMenuOpen] = useState(false)
  return (
    <div className="flex h-full flex-col">
      <Header menuOpen={menuOpen} onMenu={() => setMenuOpen((open) => !open)} />
      {menuOpen && (
        <div id="phone-menu" className="border-b border-line bg-white md:hidden">
          <SideNav onNavigate={() => setMenuOpen(false)} />
        </div>
      )}
      <div className="flex min-h-0 flex-1">
        <aside className="hidden w-60 shrink-0 border-r border-line bg-white md:block">
          <SideNav />
        </aside>
        <main className="relative min-w-0 flex-1 overflow-y-auto">
          <div className="mx-auto max-w-6xl p-4 md:p-8">
            <Outlet />
          </div>
        </main>
      </div>
      <NoticeBar />
    </div>
  )
}
