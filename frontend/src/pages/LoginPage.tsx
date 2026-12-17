import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useHealth, useSignIn } from '../api/queries'
import { ErrorMessage } from '../components/ErrorMessage'
import { ShieldIcon } from '../components/ShieldIcon'
import { Spinner } from '../components/Spinner'
import { usePageTitle } from '../lib/usePageTitle'

/** Only paths inside this app, so the link cannot send someone to another site after sign-in. */
function safeNext(next: string | null): string {
  return next && next.startsWith('/') && !next.startsWith('//') && !next.startsWith('/login') ? next : '/cases'
}

export function LoginPage() {
  usePageTitle('Sign in')
  const [params] = useSearchParams()
  const next = safeNext(params.get('next'))
  const navigate = useNavigate()
  const health = useHealth()
  const signIn = useSignIn()
  const [password, setPassword] = useState('')

  if (health.data && (!health.data.password_required || health.data.signed_in)) return <Navigate to={next} replace />

  async function submit(e: FormEvent) {
    e.preventDefault()
    const ok = await signIn.mutateAsync(password).then(() => true, () => false)
    if (ok) navigate(next, { replace: true })
  }

  const wrong = signIn.error instanceof ApiError && signIn.error.status === 401
  return (
    <main className="flex min-h-full items-center justify-center bg-page p-4">
      <section aria-labelledby="login-title" className="w-full max-w-sm rounded-card border border-line bg-white p-6 md:p-8">
        <p className="flex items-center gap-2 text-accent">
          <ShieldIcon />
          <span className="font-display text-lg font-bold text-ink">Claim Fighter</span>
        </p>
        <h1 id="login-title" className="mt-6 text-2xl font-bold">Sign in</h1>
        <p className="mt-1 text-sm text-muted">This app holds health and personal details, so it is password protected.</p>
        <form onSubmit={submit} className="mt-6 flex flex-col gap-4" noValidate>
          <div className="flex flex-col gap-1">
            <label htmlFor="password" className="font-medium">Password</label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              autoFocus
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={wrong || undefined}
              aria-describedby={wrong ? 'password-error' : undefined}
              className="min-h-11 rounded-lg border border-line px-3"
            />
            {wrong && (
              <p id="password-error" role="alert" className="text-sm text-chip-red">
                That password is not right. Try again.
              </p>
            )}
          </div>
          {signIn.error && !wrong && <ErrorMessage error={signIn.error} />}
          <button
            type="submit"
            disabled={signIn.isPending || !password}
            className="flex min-h-11 items-center justify-center gap-2 rounded-lg bg-accent px-4 font-semibold text-white disabled:opacity-50"
          >
            {signIn.isPending && <Spinner label="Signing in" />}
            Sign in
          </button>
        </form>
      </section>
    </main>
  )
}
