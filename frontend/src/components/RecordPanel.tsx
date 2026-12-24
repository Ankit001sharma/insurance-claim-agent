import { useState } from 'react'
import { useHealth, useRecheck, useRules } from '../api/queries'
import type { Lifecycle } from '../api/types'
import { localToday } from '../lib/caseForm'
import { EventForm } from './EventForm'
import { EventHistory } from './EventHistory'
import { Panel } from './Panel'
import { Tabs } from './ui/Tabs'
import { ReplyReader } from './ReplyReader'
import { Spinner } from './Spinner'
import { buttonClass, tabPanel } from '../lib/ui'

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
      className={buttonClass('secondary', 'sm')}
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
          <Tabs
            id="record"
            label="How to record"
            className="mb-4"
            value={tab}
            onChange={(key) => {
              setTab(key)
              setRecorded(null)
            }}
            tabs={[
              { key: 'event', label: 'Record an event' },
              { key: 'reply', label: "Paste the insurer's reply", disabled: repliedAlready || !done.has('complaint_sent') },
            ]}
          />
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
          <div {...tabPanel('record', tab)}>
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
