import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useClients } from '../api/queries'
import { Chip } from '../components/Chip'
import { ClientForm } from '../components/ClientForm'
import { Empty } from '../components/Empty'
import { ErrorMessage } from '../components/ErrorMessage'
import { FormSection } from '../components/FormSection'
import { InsurerAvatar } from '../components/InsurerAvatar'
import { Loading } from '../components/Loading'
import { Button } from '../components/ui/Button'
import { PageHeader } from '../components/ui/PageHeader'
import { usePageTitle } from '../lib/usePageTitle'

/** The people the advisor makes complaints for. */
export function ClientsPage() {
  usePageTitle('Clients')
  const navigate = useNavigate()
  const clients = useClients()
  const [adding, setAdding] = useState(false)
  return (
    <section aria-labelledby="clients-title">
      <PageHeader
        id="clients-title"
        title="Clients"
        description="The people you make complaints for. Each case belongs to one client."
        actions={clients.data && !adding && <Button onClick={() => setAdding(true)}>Add a client</Button>}
        className="mb-6"
      />
      {adding && (
        <div className="mb-6">
          <FormSection title="New client">
            <div className="md:col-span-2">
              <ClientForm onSaved={(c) => navigate(`/clients/${c.id}`)} onCancel={() => setAdding(false)} />
            </div>
          </FormSection>
        </div>
      )}
      {clients.isPending && <Loading what="clients" />}
      {clients.isError && <ErrorMessage error={clients.error} onRetry={() => clients.refetch()} />}
      {clients.data?.length === 0 && !adding && (
        <Empty title="No clients yet">
          <p>Add a client here, or while making a new case.</p>
        </Empty>
      )}
      {clients.data && clients.data.length > 0 && (
        <ul className="flex flex-col gap-3">
          {clients.data.map((c) => (
            <li key={c.id}>
              <Link to={`/clients/${c.id}`} className="flex items-center gap-4 rounded-card bg-white p-4 shadow-card transition-shadow hover:shadow-raised md:p-5">
                <InsurerAvatar name={c.name} />
                <div className="min-w-0 flex-1">
                  <p className="break-words font-semibold">{c.name}</p>
                  {(c.phone || c.email) && <p className="break-words text-sm text-muted">{[c.phone, c.email].filter(Boolean).join(' · ')}</p>}
                  {!c.mine && <p className="mt-1.5"><Chip tone="grey">Another advisor's client</Chip></p>}
                </div>
                <p className="tabular shrink-0 text-sm text-muted">{c.case_count} {c.case_count === 1 ? 'case' : 'cases'}</p>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
