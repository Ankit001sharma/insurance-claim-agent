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
import { PageHeader } from '../components/ui/PageHeader'

export function DraftPage() {
  const { id = '', kind = '' } = useParams()
  const query = useCase(id)
  const [values, setValues] = useState<Record<string, string>>({})
  const title = DRAFT_LABELS[kind] ?? 'Draft'
  usePageTitle(`${title} (${id})`)
  const crumbs = [{ label: 'Cases', to: '/cases' }, { label: id, to: `/cases/${id}` }]

  if (query.isPending) return <Loading what="the draft" lines={8} />
  if (query.isError) return <ErrorMessage error={query.error} onRetry={() => query.refetch()} />
  const item = query.data
  const life = item.lifecycle
  const draft = DRAFT_LABELS[kind] ? life?.drafts?.[kind as DraftKind] : undefined
  if (!draft) {
    return (
      <>
        <PageHeader id="draft-title" title={title} crumbs={crumbs} className="mb-6" />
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
        <PageHeader id="draft-title" title={title} crumbs={crumbs}>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <Chip tone={draft.status === 'approved' ? 'green' : 'amber'}>{draft.status === 'approved' ? 'Approved' : 'Waiting for your approval'}</Chip>
            <Chip tone="grey">Version {draft.version}</Chip>
            {draft.drafted_on && <span className="text-muted">Written {showDate(draft.drafted_on)}</span>}
          </div>
        </PageHeader>
        {(draft.problems ?? []).length > 0 && (
          <div role="note" className="rounded-card bg-chip-amber-bg p-4 text-sm text-chip-amber">
            <p className="font-semibold">Check before approving</p>
            <ul className="list-disc pl-5">
              {(draft.problems ?? []).map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          </div>
        )}
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_18rem]">
          <div className="flex min-w-0 flex-col gap-6">
            <DraftLetter draft={draft} values={values} />
            {(draft.removed ?? []).length > 0 && (
              <section aria-labelledby="removed-title" className="mx-auto w-full max-w-3xl rounded-card bg-chip-grey-bg p-4 text-sm">
                <h2 id="removed-title" className="font-sans font-semibold">Left out because no source supports them</h2>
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
          {(draft.placeholders_left ?? []).length > 0 && (
            <div className="xl:sticky xl:top-4 xl:self-start">
              <BlankFields
                blanks={draft.placeholders_left ?? []}
                values={values}
                onChange={(blank, value) => setValues((v) => ({ ...v, [blank]: value }))}
              />
            </div>
          )}
        </div>
        <DraftReviewActions caseId={id} draft={draft} letter={letter} values={values} canAct={Boolean(life?.waiting)} />
      </article>
    </SourceDrawerProvider>
  )
}
