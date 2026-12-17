import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useApproveDraft, useReviseDraft } from '../api/queries'
import type { Draft } from '../api/types'
import { AFTER_APPROVAL, eventLabel, showDate } from '../lib/labels'
import { ErrorMessage } from './ErrorMessage'
import { Spinner } from './Spinner'

type Props = { caseId: string; draft: Draft; letter: string; canAct: boolean }

const BUTTON = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 font-semibold disabled:opacity-60'

export function DraftReviewActions({ caseId, draft, letter, canAct }: Props) {
  const approve = useApproveDraft(caseId, draft.kind)
  const revise = useReviseDraft(caseId, draft.kind)
  const [asking, setAsking] = useState(false)
  const [note, setNote] = useState('')
  const [copied, setCopied] = useState(false)
  const [refused, setRefused] = useState<string[]>([])
  const after = AFTER_APPROVAL[draft.kind]

  function ask(e: FormEvent) {
    e.preventDefault()
    revise.mutate(note, {
      onSuccess: (life) => {
        setRefused(life.last_error ?? [])
        if (!life.last_error?.length) {
          setAsking(false)
          setNote('')
        }
      },
    })
  }

  async function copy() {
    await navigator.clipboard.writeText(letter)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  function download() {
    const url = URL.createObjectURL(new Blob([letter], { type: 'text/plain;charset=utf-8' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `${caseId}-${draft.kind}-v${draft.version}.txt`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <section aria-label="Review" className="flex flex-col gap-3 rounded-card border border-line bg-white p-4">
      {draft.status === 'approved' ? (
        <div role="status" className="rounded-lg bg-chip-green-bg p-3 text-sm text-chip-green">
          <p className="font-semibold">Approved{draft.approved_on ? ` on ${showDate(draft.approved_on)}` : ''}.</p>
          <p className="mt-1">
            {after.send}, then record “{eventLabel(after.event)}” with the date.{' '}
            <Link to={`/cases/${caseId}#record`} className="font-semibold underline">Record it</Link>
          </p>
        </div>
      ) : (
        canAct && (
          <button
            type="button"
            onClick={() => approve.mutate(undefined, { onSuccess: (life) => setRefused(life.last_error ?? []) })}
            disabled={approve.isPending || revise.isPending}
            className={`${BUTTON} bg-accent text-white hover:bg-chip-blue`}
          >
            {approve.isPending && <Spinner label="Approving" />} Approve
          </button>
        )
      )}
      {canAct && !asking && (
        <button type="button" onClick={() => setAsking(true)} disabled={revise.isPending} className={`${BUTTON} border border-line`}>
          Ask for changes
        </button>
      )}
      {asking && (
        <form onSubmit={ask} className="flex flex-col gap-2">
          <label htmlFor="revise-note" className="text-sm font-medium">What should change?</label>
          <textarea id="revise-note" rows={3} value={note} onChange={(e) => setNote(e.target.value)} className="rounded-lg border border-line px-3 py-2" />
          <div className="flex gap-2">
            <button type="submit" disabled={revise.isPending || note.trim().length < 3} className={`${BUTTON} flex-1 bg-accent text-white`}>
              {revise.isPending && <Spinner label="Rewriting" />} {revise.isPending ? 'Rewriting the letter…' : 'Send note'}
            </button>
            <button type="button" onClick={() => setAsking(false)} disabled={revise.isPending} className={`${BUTTON} border border-line`}>
              Cancel
            </button>
          </div>
        </form>
      )}
      {refused.length > 0 && (
        <p role="alert" className="rounded-lg bg-chip-red-bg p-3 text-sm text-chip-red">{refused.join(' ')}</p>
      )}
      {(approve.isError || revise.isError) && <ErrorMessage error={approve.error ?? revise.error} />}
      <div className="flex gap-2 border-t border-line pt-3">
        <button type="button" onClick={copy} className={`${BUTTON} flex-1 border border-line`}>
          {copied ? 'Copied' : 'Copy letter'}
        </button>
        <button type="button" onClick={download} className={`${BUTTON} flex-1 border border-line`}>
          Download .txt
        </button>
      </div>
      <p className="text-xs text-muted">Nothing is sent for you. You send the letter yourself.</p>
    </section>
  )
}
