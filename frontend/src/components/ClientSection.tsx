import { UserPlus } from 'lucide-react'
import { useState } from 'react'
import { useClients, useConsent } from '../api/queries'
import { ClientForm } from './ClientForm'
import { ErrorMessage } from './ErrorMessage'
import { FormSection } from './FormSection'
import { Loading } from './Loading'
import { Button } from './ui/Button'

type Props = {
  clientId: string
  onClient: (id: string) => void
  /** The version of the consent sentence that was ticked; null when it is not ticked. */
  consent: string | null
  onConsent: (version: string | null) => void
  errors: { client?: string; consent?: string }
}

/** First step of a new case: whose it is, and that they agreed to share their papers. */
export function ClientSection({ clientId, onClient, consent, onConsent, errors }: Props) {
  const clients = useClients()
  const sentence = useConsent()
  const [adding, setAdding] = useState(false)
  const mine = (clients.data ?? []).filter((c) => c.mine)     // an admin also sees other advisors' clients
  const showForm = adding || (clients.data && mine.length === 0)

  if (clients.isPending || sentence.isPending) {
    return <FormSection id="section-client" title="Client"><Loading what="your clients" lines={2} /></FormSection>
  }
  if (clients.isError || sentence.isError) {
    return (
      <FormSection id="section-client" title="Client">
        <ErrorMessage error={clients.error ?? sentence.error} onRetry={() => { void clients.refetch(); void sentence.refetch() }} />
      </FormSection>
    )
  }

  return (
    <FormSection id="section-client" title="Client" hint="Whose claim this is. The patient can be the client or someone in their family.">
      <div className="md:col-span-2">
        {showForm ? (
          <ClientForm
            onSaved={(c) => { setAdding(false); onClient(c.id) }}
            onCancel={mine.length > 0 ? () => setAdding(false) : undefined}
          />
        ) : (
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-0 flex-[1_1_16rem]">
              <label htmlFor="client_id" className="text-sm font-medium">Client</label>
              <select
                id="client_id"
                value={clientId}
                required
                onChange={(e) => onClient(e.target.value)}
                aria-invalid={errors.client ? true : undefined}
                aria-describedby={errors.client ? 'client_id-error' : undefined}
                className={`mt-1 block min-h-11 w-full rounded-lg border bg-white px-3 py-2 text-ink focus:border-accent ${errors.client ? 'border-chip-red' : 'border-line-strong'}`}
              >
                <option value="">Choose a client</option>
                {mine.map((c) => (
                  <option key={c.id} value={c.id}>{c.phone ? `${c.name} (${c.phone})` : c.name}</option>
                ))}
              </select>
            </div>
            <Button variant="secondary" onClick={() => setAdding(true)}>
              <UserPlus aria-hidden="true" className="size-4" /> Add a client
            </Button>
          </div>
        )}
        {errors.client && <p id="client_id-error" className="mt-1 text-sm text-chip-red">{errors.client}</p>}
      </div>

      <div className="md:col-span-2">
        <label
          className={`flex min-h-11 cursor-pointer items-start gap-3 rounded-lg border p-3 ${
            consent ? 'border-accent bg-accent-tint' : errors.consent ? 'border-chip-red' : 'border-line-strong'
          }`}
        >
          <input
            id="consent"
            type="checkbox"
            required
            checked={consent !== null}
            onChange={(e) => onConsent(e.target.checked ? sentence.data.version : null)}
            aria-invalid={errors.consent ? true : undefined}
            aria-describedby={errors.consent ? 'consent-hint consent-error' : 'consent-hint'}
            className="mt-0.5 size-5 shrink-0 accent-accent"
          />
          <span className="font-medium">{sentence.data.sentence}</span>
        </label>
        <p id="consent-hint" className="mt-1 text-xs text-muted">Kept with the case: your name, the time and these exact words.</p>
        {errors.consent && <p id="consent-error" className="mt-1 text-sm text-chip-red">{errors.consent}</p>}
      </div>
    </FormSection>
  )
}
