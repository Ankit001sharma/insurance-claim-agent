import { useState, type FormEvent } from 'react'
import { useRecordEvent, useRules } from '../api/queries'
import type { EventIn } from '../api/types'
import { eventLabel, outcomeLabel } from '../lib/labels'
import { ErrorMessage } from './ErrorMessage'
import { Spinner } from './Spinner'

export type EventDraft = { kind: string; on: string; outcome: string; ombudsmanDetails: boolean; amountOffered: string }

type Props = {
  caseId: string
  kinds: string[]
  initial: EventDraft
  today: string
  lockKind?: boolean
  submitLabel?: string
  onRecorded?: (label: string) => void
}

const INPUT = 'mt-1 block min-h-11 w-full rounded-lg border border-line bg-white px-3'

/** Record one event. The API checks it; a refusal is shown here and nothing is recorded. */
export function EventForm({ caseId, kinds, initial, today, lockKind, submitLabel = 'Record', onRecorded }: Props) {
  const rules = useRules().data
  const record = useRecordEvent(caseId)
  const [form, setForm] = useState<EventDraft>(initial)
  const [refused, setRefused] = useState<string[]>([])
  const outcomes = (rules?.event_kinds[form.kind]?.outcomes as string[] | undefined) ?? []
  const isReply = form.kind === 'insurer_reply'
  const set = (patch: Partial<EventDraft>) => {
    setForm((f) => ({ ...f, ...patch }))
    setRefused([])
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    const event: EventIn = { kind: form.kind, on: form.on || null }
    const extra = event as Record<string, unknown>
    if (outcomes.length) extra.outcome = form.outcome || null
    if (isReply) extra.ombudsman_details_given = form.ombudsmanDetails
    if (isReply && form.outcome === 'partly' && form.amountOffered.trim()) extra.amount_offered_inr = Number(form.amountOffered)
    // mutateAsync, not mutate(..., {onSuccess}): this form may unmount once the case refetches
    // (e.g. after the insurer's reply), and the parent must still hear that it was recorded.
    const life = await record.mutateAsync(event).catch(() => null)
    if (!life) return
    if (life.last_error?.length) {
      setRefused(life.last_error)
      return
    }
    onRecorded?.(eventLabel(form.kind))
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      {!lockKind && (
        <div>
          <label htmlFor="event-kind" className="text-sm font-medium">What happened</label>
          <select id="event-kind" className={INPUT} value={form.kind} onChange={(e) => set({ kind: e.target.value, outcome: '' })}>
            {kinds.map((k) => (
              <option key={k} value={k}>{eventLabel(k)}</option>
            ))}
          </select>
        </div>
      )}
      <div>
        <label htmlFor={`event-on-${lockKind ? 'reply' : 'any'}`} className="text-sm font-medium">Date</label>
        <input
          id={`event-on-${lockKind ? 'reply' : 'any'}`}
          type="date"
          max={today}
          className={INPUT}
          value={form.on}
          onChange={(e) => set({ on: e.target.value })}
        />
      </div>
      {outcomes.length > 0 && (
        <div>
          <label htmlFor={`event-outcome-${lockKind ? 'reply' : 'any'}`} className="text-sm font-medium">Outcome</label>
          <select
            id={`event-outcome-${lockKind ? 'reply' : 'any'}`}
            className={INPUT}
            value={form.outcome}
            onChange={(e) => set({ outcome: e.target.value })}
          >
            <option value="">Choose…</option>
            {outcomes.map((o) => (
              <option key={o} value={o}>{outcomeLabel(form.kind, o)}</option>
            ))}
          </select>
        </div>
      )}
      {isReply && form.outcome === 'partly' && (
        <div>
          <label htmlFor={`event-amount-${lockKind ? 'reply' : 'any'}`} className="text-sm font-medium">Amount offered (rupees)</label>
          <input
            id={`event-amount-${lockKind ? 'reply' : 'any'}`}
            type="number"
            min="0"
            step="any"
            inputMode="decimal"
            className={INPUT}
            value={form.amountOffered}
            onChange={(e) => set({ amountOffered: e.target.value })}
          />
        </div>
      )}
      {isReply && (
        <label className="flex min-h-11 items-center gap-2 text-sm">
          <input type="checkbox" checked={form.ombudsmanDetails} onChange={(e) => set({ ombudsmanDetails: e.target.checked })} />
          The letter gave the Ombudsman's contact details
        </label>
      )}
      {refused.length > 0 && (
        <div role="alert" className="rounded-lg bg-chip-red-bg p-3 text-sm text-chip-red">
          <p className="font-semibold">Not recorded:</p>
          <ul className="list-disc pl-5">
            {refused.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </div>
      )}
      {record.isError && <ErrorMessage error={record.error} />}
      <button
        type="submit"
        disabled={record.isPending}
        className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-accent px-4 font-semibold text-white hover:bg-chip-blue disabled:opacity-60"
      >
        {record.isPending && <Spinner label="Recording" />} {submitLabel}
      </button>
    </form>
  )
}
