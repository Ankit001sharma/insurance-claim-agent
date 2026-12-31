import { useMe } from '../api/queries'
import { AdvisorList } from './AdvisorList'
import { ErrorMessage } from './ErrorMessage'
import { Loading } from './Loading'
import { Panel } from './Panel'
import { SettingsRow } from './SettingsRow'

/** The signed-in advisor's account and, for admins, everyone's. Both read-only. */
export function AccountSettings() {
  const me = useMe()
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
        {a.role === 'advisor' && <p className="mt-3 text-sm text-muted">To change your password, ask your admin.</p>}
      </Panel>
      {a.role === 'admin' && <AdvisorList />}
    </>
  )
}
