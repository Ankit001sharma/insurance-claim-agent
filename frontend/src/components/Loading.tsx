import { Spinner } from './Spinner'

export function Loading({ what }: { what: string }) {
  return (
    <p className="flex items-center gap-2 p-6 text-muted">
      <Spinner label={`Loading ${what}`} /> Loading {what}…
    </p>
  )
}
