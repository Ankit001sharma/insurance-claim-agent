import { Link } from 'react-router-dom'
import { useHealth } from '../api/queries'
import { AccountSettings } from '../components/AccountSettings'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import { Panel } from '../components/Panel'
import { SettingsRow } from '../components/SettingsRow'
import { ReminderSettings } from '../components/ReminderSettings'
import { showDate } from '../lib/labels'
import { usePageTitle } from '../lib/usePageTitle'
import { PageHeader } from '../components/ui/PageHeader'

/** Read-only: the account, and how this server is set up (from /api/health). Settings are changed in .env or on Cloud Run. */
export function SettingsPage() {
  usePageTitle('Settings')
  const health = useHealth()
  const h = health.data

  return (
    <section aria-labelledby="settings-title" className="flex max-w-3xl flex-col gap-6">
      <PageHeader
        id="settings-title"
        title="Settings"
        description="Your account, and how this server is set up. Read-only here."
      />
      <AccountSettings />
      {health.isPending && <Loading what="settings" />}
      {health.isError && <ErrorMessage error={health.error} onRetry={() => health.refetch()} />}
      {h && (
        <>
          {h.storage_temporary && (
            <div role="note" className="rounded-card border border-chip-amber-bg bg-chip-amber-bg p-4 text-chip-amber">
              <p className="font-semibold">Cases on this server are temporary</p>
              <p className="mt-1 text-sm">
                This demo runs on Cloud Run, which wipes its disk whenever the app stops or restarts (it stops after a
                while without visitors). Cases, events and drafts will be lost. Download every approved letter you need.
              </p>
            </div>
          )}
          <Panel id="server" title="This server">
            <dl>
              <SettingsRow term="Agents">
                {h.fake_agents ? 'Fake agents: canned answers, no model calls (for trying the app)' : 'Real agents'}
              </SettingsRow>
              <SettingsRow term="Model for the judge (decides)">
                <span className="font-mono text-sm">{h.model_strong}</span>
                {h.fake_agents && <span className="text-sm text-muted"> (not used while agents are fake)</span>}
              </SettingsRow>
              <SettingsRow term="Model for the other agents">
                <span className="font-mono text-sm">{h.model_fast}</span>
                {h.fake_agents && <span className="text-sm text-muted"> (not used while agents are fake)</span>}
              </SettingsRow>
              <SettingsRow term="Today, as the app sees it">{showDate(h.today)}</SettingsRow>
              <SettingsRow term="Simulated date">
                {h.simulated_today_setting
                  ? `Fixed at ${showDate(h.simulated_today_setting)} by SIMULATED_TODAY in .env. Remove it to use the real date.`
                  : h.simulated_today_allowed
                    ? 'Allowed: a request may set the date with the X-Simulated-Today header (demos and tests).'
                    : 'Off: the app uses the real date.'}
              </SettingsRow>
              <SettingsRow term="Storage">
                {h.storage_temporary
                  ? 'Temporary (lost when the server restarts)'
                  : h.storage === 'postgres'
                    ? 'Saved in a Postgres database (kept when the server restarts)'
                    : 'Saved on this computer, in data/app/'}
              </SettingsRow>
              <SettingsRow term="Agent traces">
                <Link to="/traces" className="text-accent-strong underline hover:text-accent">Open agent traces</Link>
              </SettingsRow>
              <SettingsRow term="Sign-in">
                {h.password_required ? 'Each advisor has an account' : 'Off (local development only)'}
              </SettingsRow>
            </dl>
          </Panel>
          <ReminderSettings />
        </>
      )}
    </section>
  )
}
