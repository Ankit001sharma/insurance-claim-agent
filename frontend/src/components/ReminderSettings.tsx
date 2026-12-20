import { Link } from 'react-router-dom'
import { useReminders, useSendTestEmail } from '../api/queries'
import { reminderLabel, showDate } from '../lib/labels'
import { DeadlineText } from './DeadlineText'
import { ErrorMessage } from './ErrorMessage'
import { Loading } from './Loading'
import { SettingsRow } from './SettingsRow'

const SENT_AT = new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' })

function dayList(days: number[]): string {
  const parts = days.map(String)
  const joined = parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0]
  return `${joined} day${days.length === 1 && days[0] === 1 ? '' : 's'}`
}

/** Email reminders before deadlines: how they are set up (read-only), what goes out next, a test email. */
export function ReminderSettings() {
  const reminders = useReminders()
  const test = useSendTestEmail()
  const r = reminders.data

  return (
    <section aria-labelledby="reminders-title" className="flex flex-col gap-3">
      <div>
        <h2 id="reminders-title" className="text-xl font-bold">Email reminders</h2>
        <p className="mt-1 text-muted">
          An email before your deadlines, and when any deadline passes. It names the case, insurer and date only:
          no medical details.
        </p>
      </div>
      {reminders.isPending && <Loading what="reminder settings" />}
      {reminders.isError && <ErrorMessage error={reminders.error} onRetry={() => reminders.refetch()} />}
      {r && (
        <>
          {!r.email_ready && (
            <div role="note" className="rounded-card border border-chip-amber-bg bg-chip-amber-bg p-4 text-chip-amber">
              <p className="font-semibold">Reminders are not set up yet</p>
              <ul className="mt-1 list-disc pl-5 text-sm">
                {r.problems.map((p) => <li key={p}>{p}</li>)}
              </ul>
              <p className="mt-1 text-sm">
                Set these where the app runs: in .env on your computer, or as secrets on Cloud Run (docs/DEPLOY.md).
              </p>
            </div>
          )}
          <dl className="rounded-card border border-line bg-white px-4 md:px-6">
            <SettingsRow term="Sent to">{r.to.length ? r.to.join(', ') : <span className="text-muted">Nobody yet</span>}</SettingsRow>
            <SettingsRow term="Sent from">
              {r.sender || <span className="text-muted">Not set</span>}
              <span className="text-sm text-muted"> through {r.host}</span>
            </SettingsRow>
            <SettingsRow term="When">
              Your own deadline: {r.days.length ? `${dayList(r.days)} before` : 'REMINDER_DAYS is not valid'}, and when it passes. The insurer's and the Ombudsman's:
              when they pass, so you can act.
            </SettingsRow>
            <SettingsRow term="Daily check">
              {r.scheduler_ready
                ? 'Ready: Cloud Scheduler can start it once a day (REMINDER_TOKEN is set).'
                : 'Off: REMINDER_TOKEN is not set, so nothing starts the daily check.'}
            </SettingsRow>
            <SettingsRow term="Links in emails">
              {r.app_url
                ? <span className="font-mono text-sm">{r.app_url}</span>
                : <span className="text-muted">None (APP_URL is not set): emails give the case number instead.</span>}
            </SettingsRow>
          </dl>

          <div>
            <button
              type="button"
              onClick={() => test.mutate()}
              disabled={!r.email_ready || test.isPending}
              aria-describedby="test-email-note"
              className="min-h-11 rounded-lg border border-line bg-white px-4 font-semibold disabled:opacity-50"
            >
              {test.isPending ? 'Sending…' : 'Send a test email'}
            </button>
            <p id="test-email-note" className="mt-1 text-sm text-muted">
              {r.email_ready ? 'Checks the settings. Nothing about your cases is sent.' : 'Set up email first.'}
            </p>
            <div aria-live="polite">
              {test.isSuccess && (
                <p className="mt-2 text-sm font-semibold text-chip-green">
                  Sent to {test.data.to.join(', ')}. Check the inbox (and the spam folder).
                </p>
              )}
            </div>
            {test.isError && <div className="mt-2"><ErrorMessage error={test.error} /></div>}
          </div>

          <h3 className="mt-2 font-semibold">In the next daily check</h3>
          {r.due_now.length === 0 ? (
            <p className="text-muted">Nothing due.</p>
          ) : (
            <ul className="flex flex-col rounded-card border border-line bg-white px-4 md:px-6">
              {r.due_now.map((d) => (
                <li key={`${d.case_id}-${d.id}-${d.kind}`} className="flex flex-col gap-1 border-t border-line py-3 first:border-t-0 sm:flex-row sm:gap-4">
                  <Link to={`/cases/${d.case_id}`} className="font-semibold text-accent hover:underline sm:w-48 sm:shrink-0">
                    {d.case_id}{d.insurer ? ` · ${d.insurer}` : ''}
                  </Link>
                  <DeadlineText deadline={d} />
                </li>
              ))}
            </ul>
          )}

          <h3 className="mt-2 font-semibold">Last sent</h3>
          {r.recent.length === 0 ? (
            <p className="text-muted">No reminders sent yet.</p>
          ) : (
            <ul className="flex flex-col rounded-card border border-line bg-white px-4 md:px-6">
              {r.recent.map((s) => (
                <li key={`${s.case_id}-${s.deadline_id}-${s.due}-${s.kind}`} className="flex flex-col gap-1 border-t border-line py-3 first:border-t-0 sm:flex-row sm:gap-4">
                  <Link to={`/cases/${s.case_id}`} className="font-semibold text-accent hover:underline sm:w-48 sm:shrink-0">
                    {s.case_id}
                  </Link>
                  <span className="flex flex-col">
                    <span>{s.what} ({showDate(s.due)})</span>
                    <span className="text-sm text-muted">
                      {reminderLabel(s.kind)} · sent {SENT_AT.format(new Date(s.sent_at))}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  )
}
