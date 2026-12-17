import { Link } from 'react-router-dom'

export function NotFoundPage() {
  return (
    <section className="text-center">
      <h1 className="text-2xl font-bold">Page not found</h1>
      <Link to="/cases" className="mt-4 inline-flex min-h-11 items-center text-accent underline">Go to cases</Link>
    </section>
  )
}
