import type { KeyboardEvent, ReactNode } from 'react'

type Tab<K extends string> = { key: K; label: ReactNode; disabled?: boolean }
type Props<K extends string> = {
  id: string
  label: string
  tabs: Tab<K>[]
  value: K
  onChange: (key: K) => void
  /** segmented: a small toggle on a grey track; underline: page sections, on a line. */
  variant?: 'segmented' | 'underline'
  className?: string
}

const TRACK = { segmented: 'gap-1 rounded-xl bg-chip-grey-bg p-1', underline: 'gap-0.5 border-b border-line' }
const TAB = {
  segmented: (on: boolean) => `flex-1 rounded-lg px-3 ${on ? 'bg-white text-ink shadow-sm' : 'text-muted hover:text-ink'}`,
  underline: (on: boolean) =>
    `-mb-px shrink-0 whitespace-nowrap border-b-2 px-2.5 ${on ? 'border-accent text-ink' : 'border-transparent text-muted hover:border-line-strong hover:text-ink'}`,
}

/** A row of tabs (ARIA tabs pattern; arrow keys move between them). Pair each panel with tabPanel(id, key). */
export function Tabs<K extends string>({ id, label, tabs, value, onChange, variant = 'segmented', className = '' }: Props<K>) {
  function move(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return
    const open = tabs.filter((t) => !t.disabled)
    const at = open.findIndex((t) => t.key === value)
    const next = open[(at + (e.key === 'ArrowRight' ? 1 : open.length - 1)) % open.length]
    if (!next) return
    e.preventDefault()
    onChange(next.key)
    document.getElementById(`${id}-tab-${next.key}`)?.focus()
  }
  return (
    <div role="tablist" aria-label={label} onKeyDown={move} className={`flex ${TRACK[variant]} ${className}`}>
      {tabs.map((tab) => {
        const selected = tab.key === value
        return (
          <button
            key={tab.key}
            type="button"
            role="tab"
            id={`${id}-tab-${tab.key}`}
            aria-selected={selected}
            aria-controls={`${id}-panel-${tab.key}`}
            tabIndex={selected ? 0 : -1}
            disabled={tab.disabled}
            onClick={() => onChange(tab.key)}
            className={`min-h-11 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${TAB[variant](selected)}`}
          >
            {tab.label}
          </button>
        )
      })}
    </div>
  )
}
