import type { ReactNode } from 'react'

/** A section's heading, an optional line under it, and an optional control on the right. */
export function SectionHeader({ id, title, hint, aside }: { id?: string; title: string; hint?: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
      <div className="min-w-0">
        <h2 id={id} className="text-xl font-semibold">{title}</h2>
        {hint && <p className="mt-1 text-sm text-muted">{hint}</p>}
      </div>
      {aside}
    </div>
  )
}
