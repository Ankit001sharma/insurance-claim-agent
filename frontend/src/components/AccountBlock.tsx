import { LogOut } from 'lucide-react'
import { useHealth, useMe, useSignOut } from '../api/queries'

/** Foot of the sidebar: who is signed in, and Sign out. With sign-in off there is nothing to sign out of. */
export function AccountBlock() {
  const me = useMe()
  const health = useHealth()
  const signOut = useSignOut()
  if (!me.data) return null
  const { name, firm, email } = me.data

  return (
    <div className="mt-3 border-t border-white/10 pt-3">
      <div className="min-w-0 px-3 text-sm">
        <p className="sr-only">Signed in as</p>
        <p className="truncate font-semibold text-white" title={name}>{name}</p>
        {(firm || email) && <p className="truncate text-sidebar-muted" title={firm || email}>{firm || email}</p>}
      </div>
      {health.data?.password_required && (
        <button
          type="button"
          onClick={() => signOut.mutate()}
          disabled={signOut.isPending}
          className="group mt-1 flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-left font-medium text-sidebar-text transition-colors hover:bg-white/5 hover:text-white disabled:opacity-60"
        >
          <LogOut aria-hidden="true" className="size-5 shrink-0 text-sidebar-muted group-hover:text-sidebar-text" strokeWidth={1.75} />
          Sign out
        </button>
      )}
      {signOut.isError && <p role="alert" className="px-3 pt-1 text-sm text-white">Could not sign you out. Try again.</p>}
    </div>
  )
}
