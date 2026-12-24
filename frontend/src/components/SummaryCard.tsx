import type { ReactNode } from 'react'
import { CARD } from '../lib/ui'

export function SummaryCard({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className={`p-5 ${CARD}`}>
      <p className="text-xs font-medium text-muted">{label}</p>
      <div className="mt-1.5 text-lg">{children}</div>
    </div>
  )
}
