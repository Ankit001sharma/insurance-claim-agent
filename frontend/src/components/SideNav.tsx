import { BookOpen, CalendarClock, FolderOpen, Settings, Stamp, Users, type LucideIcon } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { useApprovals } from '../api/queries'
import { AccountBlock } from './AccountBlock'
import { Brand } from './Brand'

type NavItem = { to: string; label: string; icon: LucideIcon; badge?: boolean }

const MAIN: NavItem[] = [
  { to: '/cases', label: 'Cases', icon: FolderOpen },
  { to: '/clients', label: 'Clients', icon: Users },
  { to: '/approvals', label: 'Approvals', icon: Stamp, badge: true },
  { to: '/deadlines', label: 'Deadlines', icon: CalendarClock },
  { to: '/rules', label: 'Rules library', icon: BookOpen },
]
// Agent traces is not in the nav: Settings links to it.
const BOTTOM: NavItem[] = [{ to: '/settings', label: 'Settings', icon: Settings }]

function Item({ item, waiting, onNavigate }: { item: NavItem; waiting: number; onNavigate?: () => void }) {
  const Icon = item.icon
  return (
    <li>
      <NavLink
        to={item.to}
        onClick={onNavigate}
        className={({ isActive }) =>
          `group flex min-h-11 items-center gap-3 rounded-lg px-3 font-medium transition-colors ${
            isActive
              ? 'bg-white/10 text-white shadow-[inset_3px_0_0_var(--color-sidebar-accent)]'
              : 'text-sidebar-text hover:bg-white/5 hover:text-white'
          }`
        }
      >
        {({ isActive }) => (
          <>
            <Icon aria-hidden="true" className={`size-5 shrink-0 ${isActive ? 'text-sidebar-accent' : 'text-sidebar-muted group-hover:text-sidebar-text'}`} strokeWidth={1.75} />
            <span className="flex-1">{item.label}</span>
            {item.badge && waiting > 0 && (
              <span className="rounded-full bg-sidebar-accent px-2 py-0.5 text-xs font-semibold text-sidebar">
                <span aria-hidden="true">{waiting}</span>
                <span className="sr-only">, {waiting} waiting</span>
              </span>
            )}
          </>
        )}
      </NavLink>
    </li>
  )
}

/** The navy sidebar: product mark, the main links, then Settings and the account at the bottom. Also the phone drawer's content. */
export function SideNav({ onNavigate }: { onNavigate?: () => void }) {
  const approvals = useApprovals()
  const waiting = approvals.data?.length ?? 0
  return (
    <div className="on-navy flex h-full flex-col overflow-y-auto bg-sidebar px-3 py-4">
      <div className="px-2 pb-6">
        <Brand onNavigate={onNavigate} />
      </div>
      <nav aria-label="Main" className="flex flex-1 flex-col">
        <ul className="flex flex-col gap-1">
          {MAIN.map((item) => (
            <Item key={item.to} item={item} waiting={waiting} onNavigate={onNavigate} />
          ))}
        </ul>
        <ul className="mt-auto flex flex-col gap-1 border-t border-white/10 pt-3">
          {BOTTOM.map((item) => (
            <Item key={item.to} item={item} waiting={waiting} onNavigate={onNavigate} />
          ))}
        </ul>
      </nav>
      <AccountBlock />
    </div>
  )
}
