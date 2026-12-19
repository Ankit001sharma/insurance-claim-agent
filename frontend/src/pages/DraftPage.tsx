import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useCase } from '../api/queries'
import type { DraftKind } from '../api/types'
import { BlankFields } from '../components/BlankFields'
import { Chip } from '../components/Chip'
import { DraftLetter } from '../components/DraftLetter'
import { DraftReviewActions } from '../components/DraftReviewActions'
import { Empty } from '../components/Empty'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import { SourceDrawerProvider } from '../components/SourceDrawerProvider'
import { fillBlanks } from '../lib/blanks'
import { DRAFT_LABELS, showDate } from '../lib/labels'
import { usePageTitle } from '../lib/usePageTitle'

export function DraftPage() {
  const { id = '', kind = '' } = useParams()
  const query = useCase(id)
  const [values, setValues] = useState<Record<string, string>>({})
  const title = DRAFT_LABELS[kind] ?? 'Draft'
  usePageTitle(`${title} (${id})`)
  const crumbs = (
    <nav aria-label="Breadcrumb" className="mb-2 text-sm text-muted">
      <Link to="/cases" className="hover:underline">Cases</Link> /{' '}
      <Link to={`/cases/${id}`} className="hover:underline">{id}</Link> / {title}
    </nav>
  )

  if (query.isPending) return <Loading what="the draft" lines={8} />
  if (query.isError) return <ErrorMessage error={query.error} onRetry={() => query.refetch()} />
  const item = query.data
  const life = item.lifecycle
  const draft = DRAFT_LABELS[kind] ? life?.drafts?.[kind as DraftKind] : undefined
  if (!draft) {
    return (
      <>
        {crumbs}
        <Empty title={`No ${title.toLowerCase()} yet`}>
          <p>A draft is written when the case reaches the step that needs it.</p>
          <Link to={`/cases/${id}`} className="mt-3 inline-flex min-h-11 items-center text-accent underline">Back to the case</Link>
        </Empty>
      </>
    )
  }
  const letter = fillBlanks(draft.text, values)
  return (
    <SourceDrawerProvider documents={item.documents} caseText={item.case_text} letters={life?.letters}>
      <article aria-labelledby="draft-title" className="flex flex-col gap-6">
        <header>
          {crumbs}
          <h1 id="draft-title" className="text-2xl font-bold">{title}</h1>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
            <Chip tone={draft.status === 'approved' ? 'green' : 'amber'}>{draft.status === 'approved' ? 'Approved' : 'Waiting for your approval'}</Chip>
            <Chip tone="grey">Version {draft.version}</Chip>
            {draft.drafted_on && <span className="text-muted">Written {showDate(draft.drafted_on)}</span>}
          </div>
        </header>
        {(draft.problems ?? []).length > 0 && (
          <div role="note" className="rounded-lg bg-chip-amber-bg p-3 text-sm text-chip-amber">
            <p className="font-semibold">Check before approving</p>
            <ul className="list-disc pl-5">
              {(draft.problems ?? []).map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          </div>
        )}
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="flex min-w-0 flex-col gap-4">
            <DraftLetter draft={draft} values={values} />
            {(draft.removed ?? []).length > 0 && (
              <section aria-labelledby="removed-title" className="rounded-card bg-chip-grey-bg p-4 text-sm">
                <h2 id="removed-title" className="font-semibold">Left out because no source supports them</h2>
                <ul className="mt-2 flex flex-col gap-2">
                  {(draft.removed ?? []).map((r, i) => (
                    <li key={i}>
                      <p className="text-muted line-through">{r.text}</p>
                      {r.why.length > 0 && <p className="text-xs text-muted">Why: {r.why.join('; ')}</p>}
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </div>
          <div className="flex flex-col gap-4">
            <DraftReviewActions caseId={id} draft={draft} letter={letter} values={values} canAct={Boolean(life?.waiting)} />
            <BlankFields
              blanks={draft.placeholders_left ?? []}
              values={values}
              onChange={(blank, value) => setValues((v) => ({ ...v, [blank]: value }))}
            />
          </div>
        </div>
      </article>
    </SourceDrawerProvider>
  )
}
