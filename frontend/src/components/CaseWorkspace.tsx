import { useEffect, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import type { CaseDetail, ProgressRow } from '../api/types'
import { CASE_TABS, fromHash, type CaseTab } from '../lib/caseTabs'
import { tabPanel } from '../lib/ui'
import { AgentStepsPanel } from './AgentStepsPanel'
import { CaseFacts } from './CaseFacts'
import { DeadlinesPanel } from './DeadlinesPanel'
import { DebatePanel } from './DebatePanel'
import { DecisionPanel } from './DecisionPanel'
import { DocumentsPanel } from './DocumentsPanel'
import { EvidencePanel } from './EvidencePanel'
import { NextActions } from './NextActions'
import { PathStrip, PathToResolution } from './PathToResolution'
import { RecordPanel } from './RecordPanel'
import { VerdictHero } from './VerdictHero'
import { Tabs } from './ui/Tabs'

/** An assessed case: the verdict, then tabs on the left and where the case stands on the right (kept in view).
 *  The URL hash picks the tab: #evidence, #debate ... or a section inside one (#decision, #record, #deadlines). */
export function CaseWorkspace({ item, steps }: { item: CaseDetail; steps: ProgressRow[] }) {
  const life = item.lifecycle
  const a = item.assessment
  const { hash, key: visit } = useLocation()
  const navigate = useNavigate()
  const target = fromHash(decodeURIComponent(hash.slice(1)))
  const tab: CaseTab = target?.tab ?? 'overview'

  // A link to a section inside a tab (#record, #deadlines, #decision): scroll to it once its tab shows.
  // Keyed on the visit too, so following the same link twice scrolls again.
  const scrollTo = target?.scrollTo
  useEffect(() => {
    if (scrollTo) document.getElementById(scrollTo)?.scrollIntoView({ block: 'start' })
  }, [scrollTo, visit])

  function choose(key: CaseTab) {
    navigate({ hash: key === 'overview' ? '' : key }, { replace: true, preventScrollReset: true })
  }

  const count = {
    evidence: a?.evidence?.medical?.findings?.length ?? 0,
    debate: (a?.debate?.patient?.points?.length ?? 0) + (a?.debate?.insurer?.points?.length ?? 0),
  }
  const panels: Record<CaseTab, ReactNode> = {
    overview: a && <DecisionPanel assessment={a} />,
    evidence: a && <EvidencePanel assessment={a} />,
    debate: a && <DebatePanel assessment={a} />,
    letters: (
      <>
        {life && <RecordPanel caseId={item.id} life={life} />}
        {life && <DeadlinesPanel life={life} />}
        <DocumentsPanel documents={item.documents ?? []} letters={life?.documents ?? []} />
      </>
    ),
    activity: <AgentStepsPanel steps={steps} traceUrl={item.trace_url} />,
    facts: <CaseFacts item={item} />,
  }

  return (
    <div className="flex flex-col gap-6">
      <VerdictHero item={item} />
      {life && (
        <div className="xl:hidden">
          <PathStrip life={life} />
        </div>
      )}
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_19rem]">
        <div className="min-w-0">
          <div className="mb-5 overflow-x-auto">
            <Tabs
              id="case"
              label="Case sections"
              variant="underline"
              value={tab}
              onChange={choose}
              className="min-w-max"
              tabs={CASE_TABS.map((t) => ({
                key: t.key,
                label:
                  t.key === 'evidence' || t.key === 'debate' ? (
                    <>
                      {t.label} <span className="tabular ml-0.5 text-xs text-muted">{count[t.key]}</span>
                    </>
                  ) : (
                    t.label
                  ),
              }))}
            />
          </div>
          {/* Every panel stays mounted (hidden when not chosen), so a half-filled form survives a tab switch. */}
          {CASE_TABS.map((t) => (
            <div key={t.key} {...tabPanel('case', t.key)} hidden={t.key !== tab} className="flex flex-col gap-6">
              {panels[t.key]}
            </div>
          ))}
        </div>
        {life && (
          <aside aria-label="Where the case stands" className="flex min-w-0 flex-col gap-6 xl:sticky xl:top-4 xl:max-h-[calc(100dvh-2rem)] xl:self-start xl:overflow-y-auto">
            <div className="hidden xl:block">
              <PathToResolution life={life} />
            </div>
            <NextActions caseId={item.id} life={life} />
          </aside>
        )}
      </div>
    </div>
  )
}
