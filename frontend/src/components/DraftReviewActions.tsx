import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useApproveDraft, useReviseDraft } from '../api/queries'
import type { Draft } from '../api/types'
import { blankLabel } from '../lib/blanks'
import { AFTER_APPROVAL, DRAFT_LABELS, eventLabel, showDate } from '../lib/labels'
import { unfilled, wordLetter } from '../lib/wordLetter'
import { ErrorMessage } from './ErrorMessage'
import { Spinner } from './Spinner'
import { buttonClass } from '../lib/ui'

type Props = { caseId: string; draft: Draft; letter: string; values: Record<string, string>; canAct: boolean }

const PRIMARY = buttonClass()
const SECONDARY = buttonClass('secondary')

export function DraftReviewActions({ caseId, draft, letter, values, canAct }: Props) {
  const approve = useApproveDraft(caseId, draft.kind)
  const revise = useReviseDraft(caseId, draft.kind)
  const [asking, setAsking] = useState(false)
  const [note, setNote] = useState('')
  const [copied, setCopied] = useState(false)
  const [refused, setRefused] = useState<string[]>([])
  const [making, setMaking] = useState(false)
  const [wordError, setWordError] = useState(false)
  const after = AFTER_APPROVAL[draft.kind]
  const approved = draft.status === 'approved'
  const empty = unfilled(draft.text, values)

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

  function save(blob: Blob, ending: string) {
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${caseId}-${draft.kind}-v${draft.version}.${ending}`
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  async function downloadWord() {
    setMaking(true)
    setWordError(false)
    try {
      save(await wordLetter(draft.text, values, `${DRAFT_LABELS[draft.kind]} (${caseId})`), 'docx')
    } catch {
      setWordError(true)
    } finally {
      setMaking(false)
    }
  }

  return (
    <section aria-label="Review" className="flex flex-col gap-3 rounded-card bg-white shadow-card p-4">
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
            className={PRIMARY}
          >
            {approve.isPending && <Spinner label="Approving" />} Approve
          </button>
        )
      )}
      {canAct && !asking && (
        <button type="button" onClick={() => setAsking(true)} disabled={revise.isPending} className={SECONDARY}>
          Ask for changes
        </button>
      )}
      {asking && (
        <form onSubmit={ask} className="flex flex-col gap-2">
          <label htmlFor="revise-note" className="text-sm font-medium">What should change?</label>
          <textarea id="revise-note" rows={3} value={note} onChange={(e) => setNote(e.target.value)} className="rounded-lg border border-line-strong bg-white px-3 py-2 focus:border-accent" />
          <div className="flex gap-2">
            <button type="submit" disabled={revise.isPending || note.trim().length < 3} className={`${PRIMARY} flex-1`}>
              {revise.isPending && <Spinner label="Rewriting" />} {revise.isPending ? 'Rewriting the letter…' : 'Send note'}
            </button>
            <button type="button" onClick={() => setAsking(false)} disabled={revise.isPending} className={SECONDARY}>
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
        <button type="button" onClick={copy} className={`${SECONDARY} flex-1`}>
          {copied ? 'Copied' : 'Copy letter'}
        </button>
        <button
          type="button"
          onClick={() => save(new Blob([letter], { type: 'text/plain;charset=utf-8' }), 'txt')}
          className={`${SECONDARY} flex-1`}
        >
          Download .txt
        </button>
      </div>
      <button
        type="button"
        onClick={downloadWord}
        disabled={!approved || making}
        aria-describedby="word-note"
        className={SECONDARY}
      >
        {making && <Spinner label="Making the Word file" />} Download for Word (.docx)
      </button>
      <p id="word-note" className="text-xs text-muted">
        {!approved
          ? 'Approve the letter first, so only an approved letter leaves the app.'
          : empty.length > 0
            ? `Still empty, and highlighted in the file: ${empty.map(blankLabel).join(', ')}.`
            : 'Your filled-in details are put in the file here, in this browser; they are not sent anywhere.'}
      </p>
      {wordError && <p role="alert" className="text-sm text-chip-red">The Word file could not be made. Try again, or use Copy letter.</p>}
      <p className="text-xs text-muted">Nothing is sent for you. You send the letter yourself.</p>
    </section>
  )
}
