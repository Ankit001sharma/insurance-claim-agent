import { AlertCircle, Check, Circle, CircleDashed } from 'lucide-react'
import type { SectionState } from '../lib/caseForm'

type Item = { id: string; title: string; state: SectionState }

const MARK: Record<SectionState, { icon: typeof Check; className: string; words: string }> = {
  done: { icon: Check, className: 'bg-chip-green text-white', words: 'filled in' },
  todo: { icon: Circle, className: 'text-muted', words: 'to fill in' },
  optional: { icon: CircleDashed, className: 'text-muted', words: 'optional' },
  error: { icon: AlertCircle, className: 'text-chip-red', words: 'needs attention' },
}

/** The form's sections, each ticked off once its required fields have something in them. Links jump to it. */
export function FormIndex({ items }: { items: Item[] }) {
  const left = items.filter((i) => i.state === 'todo' || i.state === 'error').length
  return (
    <nav aria-label="Form sections" className="flex flex-col gap-3">
      <p className="text-sm font-semibold text-muted">
        {left === 0 ? 'Ready to create' : `${left} section${left === 1 ? '' : 's'} to finish`}
      </p>
      <ol className="flex flex-col gap-0.5">
        {items.map((item) => {
          const mark = MARK[item.state]
          const Icon = mark.icon
          return (
            <li key={item.id}>
              <a
                href={`#${item.id}`}
                className="flex min-h-11 items-center gap-3 rounded-lg px-2 text-sm font-medium text-ink hover:bg-white hover:shadow-card"
              >
                <span className={`flex size-6 shrink-0 items-center justify-center rounded-full ${mark.className}`} aria-hidden="true">
                  <Icon className={item.state === 'done' ? 'size-3.5' : 'size-5'} strokeWidth={item.state === 'done' ? 3 : 2} />
                </span>
                <span className="flex-1">{item.title}</span>
                {item.state === 'optional' && <span className="text-xs font-normal text-muted">Optional</span>}
                <span className="sr-only">: {mark.words}</span>
              </a>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
