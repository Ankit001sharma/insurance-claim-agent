import { useState } from 'react'
import { useHealth, useRecheck, useRules } from '../api/queries'
import type { Lifecycle } from '../api/types'
import { localToday } from '../lib/caseForm'
import { EventForm } from './EventForm'
import { EventHistory } from './EventHistory'
import { Panel } from './Panel'
import { ReplyReader } from './ReplyReader'
import { Spinner } from './Spinner'

const NOT_HERE = ['draft_approved', 'draft_revision_requested']     // done from the draft page
const REPEATABLE = ['decided_to_contest']
const FOR_ACTION: Record<string, string> = {
  send_complaint_to_insurer: 'complaint_sent',
  wait_for_insurer: 'insurer_reply',
  file_with_ombudsman: 'ombudsman_filed',
  escalate_on_bima_bharosa: 'bima_bharosa_filed',
  accept_offer: 'closed_by_user',
  review_assessment: 'decided_to_contest',
}

/** What happened so far, and recording the next thing (or pasting the insurer's reply). */
export function RecordPanel({ caseId, life }: { caseId: string; life: Lifecycle }) {
  const rules = useRules().data
  const today = useHealth().data?.today ?? localToday()
  const recheck = useRecheck(caseId)
  const [tab, setTab] = useState<'event' | 'reply'>('event')
  const [recorded, setRecorded] = useState<string | null>(null)
  const onRecorded = (label: string) => {
    setRecorded(label)
    setTab('event')
  }
  const done = new Set((life.events ?? []).map((e) => String(e.kind)))
  const kinds = Object.keys(rules?.event_kinds ?? {}).filter((k) => !NOT_HERE.includes(k) && (!done.has(k) || REPEATABLE.includes(k)))
  const suggested = (life.actions ?? []).map((a) => FOR_ACTION[a.action]).find((k) => k && kinds.includes(k))
  const repliedAlready = done.has('insurer_reply')

  const recheckButton = life.waiting ? (
    <button
      type="button"
      onClick={() => recheck.mutate()}
      disabled={recheck.isPending}
      className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-line px-3 text-sm font-medium"
    >
      {recheck.isPending && <Spinner label="Re-checking" />} Re-check today
    </button>
  ) : null

  return (
    <Panel id="record" title="What happened" aside={recheckButton}>
      <EventHistory life={life} />
      {!life.waiting ? (
        <p className="mt-4 rounded-lg bg-chip-grey-bg p-3 text-sm">This case is closed. Nothing more can be recorded.</p>
      ) : (
        <div className="mt-5 border-t border-line pt-4">
          <div role="tablist" aria-label="How to record" className="mb-4 flex gap-2">
            {(
              [
                ['event', 'Record an event'],
                ['reply', "Paste the insurer's reply"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                role="tab"
                id={`record-tab-${key}`}
                aria-selected={tab === key}
                aria-controls={`record-panel-${key}`}
                disabled={key === 'reply' && (repliedAlready || !done.has('complaint_sent'))}
                onClick={() => {
                  setTab(key)
                  setRecorded(null)
                }}
                className={`min-h-11 flex-1 rounded-lg border px-2 text-sm font-medium disabled:opacity-50 ${
                  tab === key ? 'border-accent bg-chip-blue-bg text-chip-blue' : 'border-line'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
          {(repliedAlready || !done.has('complaint_sent')) && (
            <p className="-mt-2 mb-4 text-xs text-muted">
              {repliedAlready
                ? "The insurer's reply is already recorded."
                : "You can paste the insurer's reply once the complaint is recorded as sent."}
            </p>
          )}
          {recorded && (
            <p role="status" className="mb-3 rounded-lg bg-chip-green-bg p-3 text-sm text-chip-green">
              Recorded: {recorded}.
            </p>
          )}
          <div role="tabpanel" id={`record-panel-${tab}`} aria-labelledby={`record-tab-${tab}`}>
            {tab === 'event' || repliedAlready ? (
              rules ? (
                <EventForm
                  key={`${suggested}-${(life.events ?? []).length}`}
                  onRecorded={onRecorded}
                  caseId={caseId}
                  kinds={kinds}
                  today={today}
                  initial={{ kind: suggested ?? kinds[0] ?? '', on: today, outcome: '', ombudsmanDetails: false, amountOffered: '' }}
                />
              ) : (
                <Spinner label="Loading" />
              )
            ) : (
              <ReplyReader caseId={caseId} today={today} onRecorded={onRecorded} />
            )}
          </div>
        </div>
      )}
    </Panel>
  )
}
