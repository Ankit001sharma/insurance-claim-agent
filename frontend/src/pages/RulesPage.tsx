import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import { useRules } from '../api/queries'
import { CitationChip } from '../components/CitationChip'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import { SourceDrawerProvider } from '../components/SourceDrawerProvider'
import { usePageTitle } from '../lib/usePageTitle'

function VocabList({ title, items }: { title: string; items: Record<string, string> }) {
  return (
    <section className="rounded-card border border-line bg-white p-4 md:p-6">
      <h2 className="text-lg font-semibold">{title}</h2>
      <dl className="mt-3 flex flex-col gap-2 text-sm">
        {Object.entries(items).map(([id, says]) => (
          <div key={id} id={id} className="scroll-mt-4">
            <dt className="font-mono text-xs text-muted">{id}</dt>
            <dd>{says}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

/** The deadline rules (with the passage each comes from) and the vocabulary the agents must use. */
export function RulesPage() {
  usePageTitle('Rules library')
  const rules = useRules()
  const { hash } = useLocation()
  useEffect(() => {
    if (hash && rules.data) document.getElementById(decodeURIComponent(hash.slice(1)))?.scrollIntoView()
  }, [hash, rules.data])

  return (
    <SourceDrawerProvider caseText="">
      <section aria-labelledby="rules-title" className="flex flex-col gap-6">
        <div>
          <h1 id="rules-title" className="text-2xl font-bold">Rules library</h1>
          <p className="mt-1 max-w-prose text-muted">
            Deadlines and amounts are worked out by code from these rules, never by the model. Each rule shows the passage
            it comes from; open it to read the source.
          </p>
        </div>
        {rules.isPending && <Loading what="rules" />}
        {rules.isError && <ErrorMessage error={rules.error} onRetry={() => rules.refetch()} />}
        {rules.data && (
          <>
            <section className="rounded-card border border-line bg-white p-4 md:p-6">
              <h2 className="text-lg font-semibold">Deadline rules</h2>
              <ul className="mt-3 flex flex-col gap-4">
                {Object.entries(rules.data.deadline_rules).map(([id, r]) => (
                  <li key={id} id={id} className={`scroll-mt-4 rounded-lg border p-3 ${hash === `#${id}` ? 'border-accent' : 'border-line'}`}>
                    <p className="font-mono text-xs text-muted">{id}</p>
                    <p className="mt-1">{r.says}</p>
                    {r.chunk_id && r.quote ? (
                      <div className="mt-2 flex flex-col gap-1 text-sm">
                        <q className="text-muted">{r.quote}</q>
                        <CitationChip citation={{ chunk_id: r.chunk_id, quote: r.quote }} />
                      </div>
                    ) : (
                      <p className="mt-2 text-sm text-chip-amber">Not in the document index{r.source_note ? `: ${r.source_note}` : '.'}</p>
                    )}
                  </li>
                ))}
              </ul>
            </section>
            <VocabList title="Grounds for contesting a rejection" items={rules.data.patient_grounds} />
            <VocabList title="Grounds for the insurer's rejection" items={rules.data.insurer_grounds} />
            <VocabList title="Policy rules" items={rules.data.policy_rules} />
            <VocabList title="What the medical evidence agent looks for" items={rules.data.medical_points} />
          </>
        )}
      </section>
    </SourceDrawerProvider>
  )
}
