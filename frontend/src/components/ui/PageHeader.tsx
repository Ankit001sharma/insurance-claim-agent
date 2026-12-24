import { ChevronRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

export type Crumb = { label: string; to?: string }

type Props = {
  /** id of the h1, for the page's aria-labelledby. */
  id?: string
  title: ReactNode
  /** Pages above this one; the page itself is added as the last crumb when there are any. */
  crumbs?: Crumb[]
  /** Short label for this page in the breadcrumb (defaults to the title when it is text). */
  crumbLabel?: string
  description?: ReactNode
  /** Buttons on the right (under the title on phones). */
  actions?: ReactNode
  /** Chips and other details under the title. */
  children?: ReactNode
  className?: string
}

/** Title block at the top of every page: breadcrumbs, the h1, a description, details and actions. */
export function PageHeader({ id, title, crumbs, crumbLabel, description, actions, children, className = '' }: Props) {
  const here = crumbLabel ?? (typeof title === 'string' ? title : '')
  return (
    <header className={`flex flex-wrap items-start justify-between gap-4 ${className}`}>
      <div className="min-w-0 flex-[1_1_20rem]">
        {crumbs && crumbs.length > 0 && (
          <nav aria-label="Breadcrumb" className="mb-2">
            <ol className="flex flex-wrap items-center gap-1 text-sm text-muted">
              {crumbs.map((c) => (
                <li key={c.label} className="flex items-center gap-1">
                  {c.to ? <Link to={c.to} className="rounded hover:text-ink hover:underline">{c.label}</Link> : c.label}
                  <ChevronRight aria-hidden="true" className="size-3.5 text-muted" />
                </li>
              ))}
              {here && <li aria-current="page" className="min-w-0 truncate text-ink">{here}</li>}
            </ol>
          </nav>
        )}
        <h1 id={id} className="text-2xl text-ink md:text-3xl">{title}</h1>
        {description && <div className="mt-2 max-w-prose text-muted">{description}</div>}
        {children && <div className="mt-3">{children}</div>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </header>
  )
}
