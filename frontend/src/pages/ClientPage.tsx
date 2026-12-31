import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useClient } from '../api/queries'
import { CaseList } from '../components/CaseList'
import { Chip } from '../components/Chip'
import { ClientForm } from '../components/ClientForm'
import { Empty } from '../components/Empty'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import { Panel } from '../components/Panel'
import { Button, ButtonLink } from '../components/ui/Button'
import { PageHeader } from '../components/ui/PageHeader'
import { byNextDeadline } from '../lib/cases'
import { usePageTitle } from '../lib/usePageTitle'

/** One client: their details (which can be edited) and their cases. */
export function ClientPage() {
  const { id = '' } = useParams()
  const query = useClient(id)
  const [editing, setEditing] = useState(false)
  usePageTitle(query.data?.name ?? 'Client')

  if (query.isPending) return <Loading what="the client" lines={6} />
  if (query.error instanceof ApiError && query.error.status === 404) {
    return (
      <Empty title="No such client">
        <Link to="/clients" className="text-accent underline">Back to clients</Link>
      </Empty>
    )
  }
  if (query.isError) return <ErrorMessage error={query.error} onRetry={() => query.refetch()} />
  const client = query.data

  return (
    <article aria-labelledby="client-title" className="flex flex-col gap-6">
      <PageHeader
        id="client-title"
        title={client.name}
        crumbs={[{ label: 'Clients', to: '/clients' }]}
        actions={client.mine && <ButtonLink to={`/cases/new?client=${client.id}`}>New case for this client</ButtonLink>}
      >
        {!client.mine && <Chip tone="grey">Another advisor's client</Chip>}
      </PageHeader>

      <Panel id="details" title="Details">
        {editing ? (
          <ClientForm client={client} onSaved={() => setEditing(false)} onCancel={() => setEditing(false)} />
        ) : (
          <div className="flex flex-wrap items-end justify-between gap-4">
            <dl className="grid min-w-0 gap-x-10 gap-y-3 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-xs text-muted">Phone</dt>
                <dd className="break-words">{client.phone ?? '—'}</dd>
              </div>
              <div className="min-w-0">
                <dt className="text-xs text-muted">Email</dt>
                <dd className="break-words">{client.email ?? '—'}</dd>
              </div>
            </dl>
            <Button variant="secondary" size="sm" onClick={() => setEditing(true)}>Edit details</Button>
          </div>
        )}
      </Panel>

      <section aria-labelledby="client-cases-title">
        <h2 id="client-cases-title" className="mb-3 text-xl font-semibold">
          Cases <span className="tabular font-sans text-base font-normal text-muted">{client.cases.length}</span>
        </h2>
        {client.cases.length === 0 ? (
          <p className="rounded-card bg-white/70 px-6 py-10 text-center text-muted shadow-card">No cases for this client yet.</p>
        ) : (
          <CaseList cases={byNextDeadline(client.cases)} />
        )}
      </section>
    </article>
  )
}
