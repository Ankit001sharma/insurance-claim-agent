import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { ApiError } from '../api/client'
import { useHealth, useSignIn } from '../api/queries'
import { ErrorMessage } from '../components/ErrorMessage'
import { ShieldIcon } from '../components/ShieldIcon'
import { Spinner } from '../components/Spinner'
import { SAMPLE_CASE_URL, TRUST_POINTS } from '../lib/trust'
import { buttonClass } from '../lib/ui'
import { usePageTitle } from '../lib/usePageTitle'

/** Only paths inside this app, so the link cannot send someone to another site after sign-in. */
function safeNext(next: string | null): string {
  return next && next.startsWith('/') && !next.startsWith('//') && !next.startsWith('/login') ? next : '/cases'
}

function BrandPanel() {
  return (
    <div className="on-navy flex flex-col justify-between gap-10 bg-sidebar px-6 py-8 text-sidebar-text md:px-12 md:py-12">
      <p className="flex items-center gap-3">
        <span className="flex size-10 items-center justify-center rounded-xl bg-accent text-white">
          <ShieldIcon className="size-6" />
        </span>
        <span className="font-display text-xl font-semibold text-white">Claim Fighter</span>
      </p>
      <div className="max-w-md">
        <p className="font-display text-3xl leading-tight font-semibold text-white md:text-4xl">
          A team of agents for a rejected health insurance claim.
        </p>
        <p className="mt-4">
          They investigate the rejection, argue both sides, and manage the case from your complaint to the insurer through
          to the Ombudsman.
        </p>
        <ul className="mt-8 hidden flex-col gap-4 md:flex">
          {TRUST_POINTS.map(({ icon: Icon, text }) => (
            <li key={text} className="flex items-start gap-3">
              <Icon aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-sidebar-accent" strokeWidth={1.75} />
              <span>{text}</span>
            </li>
          ))}
        </ul>
      </div>
      <p className="hidden text-xs text-sidebar-muted md:block">It is not legal advice; you decide what to send.</p>
    </div>
  )
}

export function LoginPage() {
  usePageTitle('Sign in')
  const [params] = useSearchParams()
  const next = safeNext(params.get('next'))
  const navigate = useNavigate()
  const health = useHealth()
  const signIn = useSignIn()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  if (health.data && (!health.data.password_required || health.data.signed_in)) return <Navigate to={next} replace />

  async function submit(e: FormEvent) {
    e.preventDefault()
    const ok = await signIn.mutateAsync({ email, password }).then(() => true, () => false)
    if (ok) navigate(next, { replace: true })
  }

  const wrong = signIn.error instanceof ApiError && signIn.error.status === 401
  const field = {
    required: true,
    'aria-invalid': wrong || undefined,
    'aria-describedby': wrong ? 'login-error' : undefined,
    className: `min-h-11 rounded-lg border bg-white px-3 focus:border-accent ${wrong ? 'border-chip-red' : 'border-line-strong'}`,
  }
  return (
    <main className="grid min-h-full bg-page md:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
      <BrandPanel />
      <div className="flex items-center justify-center p-6 md:p-12">
        <section aria-labelledby="login-title" className="w-full max-w-sm">
          <h1 id="login-title" className="text-3xl">Sign in</h1>
          <p className="mt-2 text-muted">This app holds health and personal details, so it is password protected.</p>
          <form onSubmit={submit} className="mt-8 flex flex-col gap-4" noValidate>
            <div className="flex flex-col gap-1">
              <label htmlFor="email" className="font-medium">Email</label>
              <input
                id="email"
                type="email"
                autoComplete="username"
                autoFocus
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                {...field}
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="password" className="font-medium">Password</label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                {...field}
              />
              {wrong && (
                <p id="login-error" role="alert" className="text-sm text-chip-red">
                  That email or password is not right. Try again.
                </p>
              )}
            </div>
            {signIn.error && !wrong && <ErrorMessage error={signIn.error} />}
            <button type="submit" disabled={signIn.isPending || !email.trim() || !password} className={buttonClass()}>
              {signIn.isPending && <Spinner label="Signing in" />}
              Sign in
            </button>
          </form>
          <p className="mt-8 text-sm text-muted">
            No account?{' '}
            <a href={SAMPLE_CASE_URL} className="font-medium text-accent-strong underline">See a sample case</a>{' '}
            made from synthetic papers.
          </p>
        </section>
      </div>
    </main>
  )
}
