import type { ReactNode } from 'react'
import { CARD } from '../lib/ui'
import { SectionHeader } from './ui/SectionHeader'

export function Panel({ id, title, aside, children }: { id: string; title: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={`scroll-mt-4 p-5 md:p-7 ${CARD}`}>
      <SectionHeader id={`${id}-title`} title={title} aside={aside} />
      {children}
    </section>
  )
}
