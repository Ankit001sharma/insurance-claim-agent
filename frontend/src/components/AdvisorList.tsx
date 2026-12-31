import { useAdvisors } from '../api/queries'
import { showDateTime } from '../lib/labels'
import { Chip } from './Chip'
import { ErrorMessage } from './ErrorMessage'
import { Loading } from './Loading'
import { Panel } from './Panel'

/** Everyone with an account. Admins only: the API refuses other advisors. */
export function AdvisorList() {
  const advisors = useAdvisors()
  return (
    <Panel id="advisors" title="Advisors">
      {advisors.isPending && <Loading what="advisors" lines={3} />}
      {advisors.isError && <ErrorMessage error={advisors.error} onRetry={() => advisors.refetch()} />}
      {advisors.data?.length === 0 && <p className="text-muted">No accounts yet. This app is running with sign-in off.</p>}
      {advisors.data && advisors.data.length > 0 && (
        <ul>
          {advisors.data.map((a) => (
            <li key={a.id} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 border-t border-line py-3 first:border-t-0 first:pt-0">
              <div className="min-w-0 flex-[1_1_14rem]">
                <p className="font-semibold break-words">{a.name}</p>
                <p className="text-sm break-words text-muted">{a.email}</p>
                <p className="text-sm break-words text-muted">
                  {[a.firm, a.irdai_licence && `Licence ${a.irdai_licence}`].filter(Boolean).join(' · ')}
                </p>
              </div>
              <div className="flex flex-col gap-1 text-sm text-muted sm:items-end">
                <span className="flex gap-2">
                  {a.role === 'admin' && <Chip tone="accent">Admin</Chip>}
                  {!a.active && <Chip tone="grey">Disabled</Chip>}
                </span>
                {a.last_login_at ? `Last signed in ${showDateTime(a.last_login_at)}` : 'Never signed in'}
              </div>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-3 text-sm text-muted">
        Accounts are added, disabled and given new passwords with <span className="font-mono">scripts/advisors.py</span>.
      </p>
    </Panel>
  )
}
