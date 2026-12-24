import { useId, type ReactNode } from 'react'
import { CARD } from '../lib/ui'
import { SectionHeader } from './ui/SectionHeader'

export function FormSection({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  const id = useId()
  return (
    <section aria-labelledby={id} className={`p-5 md:p-7 ${CARD}`}>
      <SectionHeader id={id} title={title} hint={hint} />
      <div className="grid gap-4 md:grid-cols-2">{children}</div>
    </section>
  )
}
