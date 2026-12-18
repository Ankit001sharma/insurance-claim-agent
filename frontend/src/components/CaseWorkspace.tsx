import type { CaseDetail, ProgressRow } from '../api/types'
import { AgentStepsPanel } from './AgentStepsPanel'
import { CaseFacts } from './CaseFacts'
import { DeadlinesPanel } from './DeadlinesPanel'
import { DebatePanel } from './DebatePanel'
import { DecisionPanel } from './DecisionPanel'
import { DocumentsPanel } from './DocumentsPanel'
import { EvidencePanel } from './EvidencePanel'
import { NextActions } from './NextActions'
import { PathToResolution } from './PathToResolution'
import { RecordPanel } from './RecordPanel'
import { SummaryCards } from './SummaryCards'

/** An assessed case: summary cards, then what the team found (left) and where the case stands (right). */
export function CaseWorkspace({ item, steps }: { item: CaseDetail; steps: ProgressRow[] }) {
  const life = item.lifecycle
  return (
    <div className="flex flex-col gap-6">
      <SummaryCards item={item} />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <div className="flex min-w-0 flex-col gap-6">
          {item.assessment && <DecisionPanel assessment={item.assessment} />}
          {item.assessment && <EvidencePanel assessment={item.assessment} />}
          {item.assessment && <DebatePanel assessment={item.assessment} />}
          <AgentStepsPanel steps={steps} traceUrl={item.trace_url} />
        </div>
        <div className="flex min-w-0 flex-col gap-6">
          {life && <PathToResolution life={life} />}
          {life && <NextActions caseId={item.id} life={life} />}
          {life && <DeadlinesPanel life={life} />}
          {life && <RecordPanel caseId={item.id} life={life} />}
          <DocumentsPanel documents={item.documents ?? []} letters={life?.documents ?? []} />
          <CaseFacts item={item} />
        </div>
      </div>
    </div>
  )
}
