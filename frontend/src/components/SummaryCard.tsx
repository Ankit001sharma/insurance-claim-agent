import type { ReactNode } from 'react'

export function SummaryCard({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="rounded-card border border-line bg-white p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-muted">{label}</p>
      <div className="mt-1">{children}</div>
    </div>
  )
}
