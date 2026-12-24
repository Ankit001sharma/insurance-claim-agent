import { Navigate } from 'react-router-dom'
import { useHealth } from '../api/queries'

/** "/": the cases list when signed in (or when no password is set), otherwise the public welcome page. */
export function RootRedirect() {
  const health = useHealth()
  if (health.isPending) return null
  const visitor = health.data?.password_required && !health.data.signed_in
  return <Navigate to={visitor ? '/welcome' : '/cases'} replace />
}
