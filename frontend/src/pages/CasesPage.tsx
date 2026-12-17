import { Link } from 'react-router-dom'
import { useCases } from '../api/queries'
import { CaseCard } from '../components/CaseCard'
import { CaseTable } from '../components/CaseTable'
import { Empty } from '../components/Empty'
import { ErrorMessage } from '../components/ErrorMessage'
import { Loading } from '../components/Loading'
import { byNextDeadline } from '../lib/cases'
import { usePageTitle } from '../lib/usePageTitle'

function NewCaseButton() {
  return (
    <Link to="/cases/new" className="inline-flex min-h-11 items-center rounded-lg bg-accent px-4 font-semibold text-white hover:bg-chip-blue">
      New case
    </Link>
  )
}

export function CasesPage() {
  usePageTitle('Cases')
  const cases = useCases()
  return (
    <section aria-labelledby="cases-title">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <h1 id="cases-title" className="text-2xl font-bold">Cases</h1>
        <NewCaseButton />
      </div>
      {cases.isPending && <Loading what="cases" />}
      {cases.isError && <ErrorMessage error={cases.error} onRetry={() => cases.refetch()} />}
      {cases.data && cases.data.length === 0 && (
        <Empty title="No cases yet">
          <p>
            A case is one rejected health insurance claim. Enter what the rejection letter says and the facts of the
            hospital stay; the agents check whether the rejection can be contested, then the app tracks the deadlines
            and drafts the complaints for you to approve and send.
          </p>
          <div className="mt-4">
            <NewCaseButton />
          </div>
        </Empty>
      )}
      {cases.data && cases.data.length > 0 && (
        <>
          <div className="hidden md:block">
            <CaseTable cases={byNextDeadline(cases.data)} />
          </div>
          <ul className="flex flex-col gap-3 md:hidden">
            {byNextDeadline(cases.data).map((c) => (
              <li key={c.id}>
                <CaseCard item={c} />
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}
