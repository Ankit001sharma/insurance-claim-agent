import { useState, type FormEvent } from 'react'
import { ApiError } from '../api/client'
import { useChangePassword } from '../api/queries'
import { ErrorMessage } from './ErrorMessage'
import { Spinner } from './Spinner'
import { Button } from './ui/Button'

const MIN_LENGTH = 12 // backend/core/passwords.py checks it again

type InputProps = { id: string; label: string; value: string; onChange: (v: string) => void; autoComplete: string; hint?: string; error?: string }

function PasswordInput({ id, label, value, onChange, autoComplete, hint, error }: InputProps) {
  return (
    <div>
      <label htmlFor={id} className="text-sm font-medium">{label}</label>
      <input
        id={id}
        type="password"
        required
        autoComplete={autoComplete}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
        className={`mt-1 block min-h-11 w-full rounded-lg border bg-white px-3 focus:border-accent ${error ? 'border-chip-red' : 'border-line-strong'}`}
      />
      {hint && !error && <p id={`${id}-hint`} className="mt-1 text-xs text-muted">{hint}</p>}
      {error && <p id={`${id}-error`} role="alert" className="mt-1 text-sm text-chip-red">{error}</p>}
    </div>
  )
}

const EMPTY = { current: '', next: '', again: '' }

/** Change your own password: asks for the current one first. */
export function ChangePassword({ email }: { email: string }) {
  const change = useChangePassword()
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState(EMPTY)
  const [errors, setErrors] = useState<Partial<typeof EMPTY>>({})
  const put = (field: keyof typeof EMPTY) => (value: string) => {
    setForm((f) => ({ ...f, [field]: value }))
    setErrors((e) => ({ ...e, [field]: undefined }))
    if (field === 'current') change.reset()
  }
  function close() {
    setOpen(false)
    setForm(EMPTY)
    setErrors({})
  }
  function submit(e: FormEvent) {
    e.preventDefault()
    if (change.isPending) return
    const found = {
      current: form.current ? undefined : 'Enter your current password.',
      next: form.next.length >= MIN_LENGTH ? undefined : `Use at least ${MIN_LENGTH} characters.`,
      again: form.again === form.next ? undefined : 'The two new passwords are not the same.',
    }
    setErrors(found)
    if (found.current || found.next || found.again) return
    change.mutate({ current: form.current, new: form.next }, { onSuccess: close })
  }

  if (!open) {
    return (
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Button variant="secondary" size="sm" onClick={() => { change.reset(); setOpen(true) }}>Change password</Button>
        <p role="status" className="text-sm text-chip-green">
          {change.isSuccess && 'Password changed. You are still signed in here, and signed out everywhere else.'}
        </p>
      </div>
    )
  }
  const wrong = change.error instanceof ApiError && change.error.status === 403
  return (
    <form onSubmit={submit} noValidate aria-label="Change password" className="mt-4 flex max-w-sm flex-col gap-4 border-t border-line pt-4">
      {/* tells a password manager whose password this is */}
      <input type="email" autoComplete="username" value={email} readOnly hidden />
      <PasswordInput id="current-password" label="Current password" value={form.current} onChange={put('current')} autoComplete="current-password" error={errors.current ?? (wrong ? 'That is not your current password.' : undefined)} />
      <PasswordInput id="new-password" label="New password" value={form.next} onChange={put('next')} autoComplete="new-password" hint={`At least ${MIN_LENGTH} characters. A few unrelated words work well.`} error={errors.next} />
      <PasswordInput id="new-password-again" label="New password again" value={form.again} onChange={put('again')} autoComplete="new-password" error={errors.again} />
      {change.isError && !wrong && <ErrorMessage error={change.error} />}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" size="sm" disabled={change.isPending}>
          {change.isPending && <Spinner label="Changing password" />}
          Change password
        </Button>
        <Button variant="secondary" size="sm" onClick={close}>Cancel</Button>
      </div>
    </form>
  )
}
