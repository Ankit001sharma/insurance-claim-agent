import { useId, type ReactNode } from 'react'
import { CARD } from '../lib/ui'
import { SectionHeader } from './ui/SectionHeader'

/** One card of a form. `id` lets the section index link to it. */
export function FormSection({ id, title, hint, children }: { id?: string; title: string; hint?: string; children: ReactNode }) {
  const headingId = useId()
  return (
    <section id={id} aria-labelledby={headingId} className={`scroll-mt-4 p-5 md:p-7 ${CARD}`}>
      <SectionHeader id={headingId} title={title} hint={hint} />
      <div className="grid gap-4 md:grid-cols-2">{children}</div>
    </section>
  )
}
