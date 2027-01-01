import { useHealth, useMe } from '../api/queries'
import { AdvisorList } from './AdvisorList'
import { ChangePassword } from './ChangePassword'
import { ErrorMessage } from './ErrorMessage'
import { Loading } from './Loading'
import { Panel } from './Panel'
import { SettingsRow } from './SettingsRow'

/** The signed-in advisor's account and, for admins, everyone's. Only the password can be changed here. */
export function AccountSettings() {
  const me = useMe()
  const health = useHealth()
  if (me.isPending) return <Loading what="your account" lines={3} />
  if (me.isError) return <ErrorMessage error={me.error} onRetry={() => me.refetch()} />
  const a = me.data
  return (
    <>
      <Panel id="account" title="Your account">
        <dl>
          <SettingsRow term="Name">{a.name}</SettingsRow>
          <SettingsRow term="Firm">{a.firm || '—'}</SettingsRow>
          <SettingsRow term="IRDAI licence">{a.irdai_licence || '—'}</SettingsRow>
          <SettingsRow term="Email">{a.email || '—'}</SettingsRow>
        </dl>
        {a.role === 'advisor' && <p className="mt-3 text-sm text-muted">If any of this is wrong, ask your admin to correct it.</p>}
        {health.data?.password_required && <ChangePassword email={a.email} />}
      </Panel>
      {a.role === 'admin' && <AdvisorList />}
    </>
  )
}
