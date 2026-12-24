import { NavLink } from 'react-router-dom'
import { useApprovals } from '../api/queries'

const LINKS = [
  { to: '/cases', label: 'Cases' },
  { to: '/approvals', label: 'Approvals', badge: true },
  { to: '/deadlines', label: 'Deadlines' },
  { to: '/rules', label: 'Rules library' },
  { to: '/traces', label: 'Agent traces' },
  { to: '/settings', label: 'Settings' },
]

export function SideNav({ onNavigate }: { onNavigate?: () => void }) {
  const approvals = useApprovals()
  const waiting = approvals.data?.length ?? 0
  return (
    <nav aria-label="Main">
      <ul className="flex flex-col gap-1 p-3">
        {LINKS.map((link) => (
          <li key={link.to}>
            <NavLink
              to={link.to}
              onClick={onNavigate}
              className={({ isActive }) =>
                `flex min-h-11 items-center justify-between rounded-lg px-3 font-medium ${
                  isActive ? 'bg-accent-tint text-accent-strong' : 'text-ink hover:bg-chip-grey-bg'
                }`
              }
            >
              {link.label}
              {link.badge && waiting > 0 && (
                <span className="rounded-full bg-accent px-2 py-0.5 text-xs font-semibold text-white" aria-label={`${waiting} waiting`}>
                  {waiting}
                </span>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
