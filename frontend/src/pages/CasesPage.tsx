import { AlertTriangle, CalendarClock, FileText, FolderOpen, Scale, Send, Stamp } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { useCases } from '../api/queries'
import type { CaseSummary } from '../api/types'
import { CaseList } from '../components/CaseList'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import { ButtonLink } from '../components/ui/Button'
import { IconBadge } from '../components/ui/IconBadge'
import { PageHeader } from '../components/ui/PageHeader'
import { Stat } from '../components/ui/Stat'
import { Tabs } from '../components/ui/Tabs'
import { byNextDeadline, caseCounts, caseView, clientsOf, WARN_DAYS, type View } from '../lib/cases'
import { tabPanel } from '../lib/ui'
import { usePageTitle } from '../lib/usePageTitle'

const VIEWS: { key: View; label: string; empty: string }[] = [
  { key: 'all', label: 'All', empty: '' },
  { key: 'needs_you', label: 'Needs you', empty: 'Nothing needs you right now.' },
  { key: 'waiting', label: 'Waiting on others', empty: 'No case is waiting on the agents, the insurer or the Ombudsman.' },
  { key: 'closed', label: 'Closed', empty: 'No closed cases yet.' },
]
const isView = (v: string | null): v is View => VIEWS.some((x) => x.key === v)

function NewCaseButton() {
  return <ButtonLink to="/cases/new">New case</ButtonLink>
}

const STEPS = [
  { icon: FileText, title: 'Enter the rejection', text: 'Upload or type what the rejection letter and hospital papers say.' },
  {
    icon: Scale,
    title: 'The agents investigate',
    text: 'They check the policy and the medical records, argue both sides, and decide whether to contest. They can also conclude the rejection looks valid.',
  },
  {
    icon: Send,
    title: 'You approve and send',
    text: 'Each complaint is drafted with its sources and the deadlines are tracked. You approve every letter and send it yourself.',
  },
]

function HowItWorks() {
  return (
    <div className="rounded-card border border-dashed border-line-strong bg-white/70 px-6 py-10 md:px-10">
      <div className="mx-auto max-w-prose text-center">
        <h2 className="text-xl font-semibold">No cases yet</h2>
        <p className="mt-2 text-muted">A case is one rejected health insurance claim. Here is what happens when you add one.</p>
      </div>
      <ol className="mt-8 grid gap-6 md:grid-cols-3">
        {STEPS.map((step, i) => (
          <li key={step.title} className="flex gap-4 md:flex-col md:items-center md:text-center">
            <IconBadge icon={step.icon} />
            <div>
              <h3 className="font-semibold">
                <span className="text-muted">{i + 1}.</span> {step.title}
              </h3>
              <p className="mt-1 text-sm text-muted">{step.text}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="mt-8 flex justify-center">
        <NewCaseButton />
      </div>
    </div>
  )
}

function Overview({ cases }: { cases: CaseSummary[] }) {
  const n = caseCounts(cases)
  return (
    <ul aria-label="Overview" className="mb-8 grid grid-cols-2 gap-3 md:gap-4 lg:grid-cols-4">
      <li><Stat label="Open cases" value={n.open} icon={FolderOpen} /></li>
      <li><Stat label="Drafts to approve" value={n.drafts} icon={Stamp} tone="amber" to={n.drafts > 0 ? '/approvals' : undefined} /></li>
      <li><Stat label={`Due within ${WARN_DAYS} days`} value={n.soon} icon={CalendarClock} tone="amber" to={n.soon > 0 ? '/deadlines' : undefined} /></li>
      <li><Stat label="Overdue" value={n.overdue} icon={AlertTriangle} tone="red" to={n.overdue > 0 ? '/deadlines' : undefined} /></li>
    </ul>
  )
}

export function CasesPage() {
  usePageTitle('Cases')
  const cases = useCases()
  const [params, setParams] = useSearchParams()
  const raw = params.get('view')
  const view: View = isView(raw) ? raw : 'all'
  const set = (name: string, value: string) =>
    setParams((p) => { if (value) p.set(name, value); else p.delete(name); return p }, { replace: true })
  const setView = (v: View) => set('view', v === 'all' ? '' : v)

  const every = cases.data ?? []
  const clients = clientsOf(every)
  const client = clients.find((c) => c.id === params.get('client'))?.id ?? ''
  const all = client ? every.filter((c) => c.client?.id === client) : every
  const shown = byNextDeadline(view === 'all' ? all : all.filter((c) => caseView(c) === view))
  const count = (v: View) => (v === 'all' ? all.length : all.filter((c) => caseView(c) === v).length)

  return (
    <section aria-labelledby="cases-title">
      <PageHeader id="cases-title" title="Cases" actions={every.length > 0 && <NewCaseButton />} className="mb-6" />
      {cases.isPending && <Loading what="cases" />}
      {cases.isError && <ErrorMessage error={cases.error} onRetry={() => cases.refetch()} />}
      {cases.data && every.length === 0 && <HowItWorks />}
      {every.length > 0 && (
        <>
          <Overview cases={every} />
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div className="max-w-full overflow-x-auto">
              <Tabs
                id="cases"
                label="Show cases"
                value={view}
                onChange={setView}
                className="w-max"
                tabs={VIEWS.map((v) => ({
                  key: v.key,
                  label: (
                    <span className="whitespace-nowrap">
                      {v.label} <span className="tabular ml-1 text-muted">{count(v.key)}</span>
                    </span>
                  ),
                }))}
              />
            </div>
            {clients.length > 0 && (
              <label className="flex w-full items-center gap-2 text-sm font-medium sm:w-auto">
                Client
                <select
                  value={client}
                  onChange={(e) => set('client', e.target.value)}
                  className="min-h-11 min-w-0 flex-1 rounded-lg border border-line-strong bg-white px-3 font-normal text-ink focus:border-accent sm:max-w-64"
                >
                  <option value="">All clients</option>
                  {clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </label>
            )}
          </div>
          <div {...tabPanel('cases', view)}>
            {shown.length === 0 ? (
              <p className="rounded-card bg-white/70 px-6 py-10 text-center text-muted shadow-card">{client ? 'None of this client’s cases are here.' : VIEWS.find((v) => v.key === view)?.empty}</p>
            ) : (
              <CaseList cases={shown} />
            )}
          </div>
        </>
      )}
    </section>
  )
}
