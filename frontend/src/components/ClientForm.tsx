import { useState, type KeyboardEvent } from 'react'
import { useSaveClient } from '../api/queries'
import type { ClientRow } from '../api/types'
import { ErrorMessage } from './ErrorMessage'
import { Field } from './Field'
import { Spinner } from './Spinner'
import { Button } from './ui/Button'

type Props = {
  /** The client to edit; leave out to add one. */
  client?: ClientRow
  onSaved: (client: ClientRow) => void
  onCancel?: () => void
}

/** A client's name, phone and email. Not a <form>, so it can sit inside the new-case form; Enter saves it. */
export function ClientForm({ client, onSaved, onCancel }: Props) {
  const save = useSaveClient(client?.id)
  const [name, setName] = useState(client?.name ?? '')
  const [phone, setPhone] = useState(client?.phone ?? '')
  const [email, setEmail] = useState(client?.email ?? '')
  const [missing, setMissing] = useState(false)

  function submit() {
    setMissing(!name.trim())
    if (!name.trim() || save.isPending) return
    // Not mutate's onSuccess: the refreshed client list can take this form off the page before that runs.
    save.mutateAsync({ name, phone: phone.trim() || null, email: email.trim() || null }).then(onSaved, () => {})   // the error is shown below
  }
  function onKeyDown(e: KeyboardEvent) {
    if (e.key !== 'Enter' || !(e.target instanceof HTMLInputElement)) return
    e.preventDefault()
    submit()
  }

  return (
    <div role="group" aria-label={client ? 'Client details' : 'New client'} onKeyDown={onKeyDown}>
      <div className="grid gap-4 md:grid-cols-2">
        <Field
          id="client_name"
          label="Client's name"
          value={name}
          onChange={(v) => { setName(v); setMissing(false) }}
          error={missing ? 'Enter the client’s name.' : undefined}
          required
          wide
        />
        <Field id="client_phone" label="Phone" type="tel" value={phone} onChange={setPhone} />
        <Field id="client_email" label="Email" type="email" value={email} onChange={setEmail} />
      </div>
      <p className="mt-3 text-xs text-muted">The AI model never sees these: they are hidden wherever they appear in the papers and text.</p>
      {save.isError && <div className="mt-3"><ErrorMessage error={save.error} /></div>}
      <div className="mt-4 flex flex-wrap gap-3">
        <Button size="sm" onClick={submit} disabled={save.isPending}>
          {save.isPending && <Spinner label="Saving" />}
          {client ? 'Save details' : 'Add client'}
        </Button>
        {onCancel && <Button size="sm" variant="secondary" onClick={onCancel}>Cancel</Button>}
      </div>
    </div>
  )
}
