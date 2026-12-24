import { useState, type FormEvent } from 'react'
import { useReadReply } from '../api/queries'
import { ErrorMessage } from './ErrorMessage'
import { EventForm } from './EventForm'
import { ReplyReadingView } from './ReplyReadingView'
import { Spinner } from './Spinner'

/** Paste the insurer's reply -> the reading -> the user checks and edits the proposed event -> confirm. */
type Props = { caseId: string; today: string; onRecorded: (label: string) => void }

export function ReplyReader({ caseId, today, onRecorded }: Props) {
  const read = useReadReply(caseId)
  const [text, setText] = useState('')
  const reading = read.data

  function submit(e: FormEvent) {
    e.preventDefault()
    read.mutate(text)
  }

  return (
    <div className="flex flex-col gap-4">
      <form onSubmit={submit} className="flex flex-col gap-2">
        <label htmlFor="reply-text" className="text-sm font-medium">The insurer's reply, pasted in full</label>
        <textarea
          id="reply-text"
          rows={6}
          value={text}
          onChange={(e) => setText(e.target.value)}
          className="block w-full rounded-lg border border-line-strong bg-white px-3 py-2 focus:border-accent"
        />
        <button
          type="submit"
          disabled={read.isPending || text.trim().length < 20}
          className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-accent px-4 font-semibold text-accent disabled:opacity-60"
        >
          {read.isPending && <Spinner label="Reading the letter" />} Read the letter
        </button>
        {read.isError && <ErrorMessage error={read.error} />}
      </form>
      {reading && (
        <section aria-label="What the letter says" className="flex flex-col gap-3 border-t border-line pt-3">
          <ReplyReadingView reading={reading} />
          <p className="text-sm font-medium">Check this, change it if needed, then confirm. Nothing is recorded until you do.</p>
          <EventForm
            key={JSON.stringify(reading.proposed_event)}
            caseId={caseId}
            kinds={['insurer_reply']}
            lockKind
            today={today}
            submitLabel="Confirm and record the reply"
            onRecorded={onRecorded}
            initial={{
              kind: 'insurer_reply',
              on: String(reading.proposed_event.on ?? ''),
              outcome: String(reading.proposed_event.outcome ?? ''),
              ombudsmanDetails: Boolean(reading.proposed_event.ombudsman_details_given),
              amountOffered: reading.proposed_event.amount_offered_inr != null ? String(reading.proposed_event.amount_offered_inr) : '',
            }}
          />
        </section>
      )}
    </div>
  )
}
