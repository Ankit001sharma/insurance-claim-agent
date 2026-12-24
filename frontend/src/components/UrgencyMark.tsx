import { AlertTriangle, Clock } from 'lucide-react'
import type { Urgency } from '../lib/cases'

/** Icon beside a pressing deadline, so urgency is not shown by colour alone. The deadline text says it in words. */
export function UrgencyMark({ level }: { level: Urgency }) {
  if (level === 'overdue') return <AlertTriangle aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-chip-red" />
  if (level === 'soon') return <Clock aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-chip-amber" />
  return null
}
