// TanStack Query hooks (cache keys below). Sign-in and sign-out drop the whole cache.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback } from 'react'
import { api } from './client'
import type { ApprovalRow, CaseDetail, CaseSummary, Created, DeadlineRow, DocumentRead, DraftKind, EmailSent, EventIn, FoundFacts, Health, Lifecycle, LoginIn, NewCase, ProgressRow, ReminderSetup, ReplyReading, Rules, Source, UploadedDocument } from './types'

export const keys = {
  cases: ['cases'] as const,
  case: (id: string) => ['case', id] as const,
  progress: (id: string) => ['progress', id] as const,
  approvals: ['approvals'] as const,
  deadlines: ['deadlines'] as const,
  health: ['health'] as const,
  reminders: ['reminders'] as const,
  rules: ['rules'] as const,
  source: (chunkId: string) => ['source', chunkId] as const,
}

export function useHealth() {
  return useQuery({ queryKey: keys.health, queryFn: () => api<Health>('/api/health'), staleTime: 60_000 })
}

/** Grounds, rules and deadline rules in plain words (they change only with a new release). */
export function useRules() {
  return useQuery({ queryKey: keys.rules, queryFn: () => api<Rules>('/api/rules'), staleTime: Infinity })
}

/** One indexed passage (a citation's source). */
export function useSource(chunkId: string | null) {
  return useQuery({
    queryKey: keys.source(chunkId ?? ''),
    queryFn: () => api<Source>(`/api/sources/${encodeURIComponent(chunkId ?? '')}`),
    enabled: Boolean(chunkId),
    staleTime: Infinity,
    retry: false,
  })
}

export function useCases() {
  return useQuery({
    queryKey: keys.cases,
    queryFn: () => api<CaseSummary[]>('/api/cases'),
    // keep the Assessing chips fresh until every case is done or failed
    refetchInterval: (query) =>
      query.state.data?.some((c) => c.job_status === 'queued' || c.job_status === 'running') ? 2000 : false,
  })
}

export function useCase(id: string) {
  return useQuery({ queryKey: keys.case(id), queryFn: () => api<CaseDetail>(`/api/cases/${encodeURIComponent(id)}`) })
}

export function useProgress(id: string, enabled: boolean) {
  return useQuery({
    queryKey: keys.progress(id),
    queryFn: () => api<ProgressRow[]>(`/api/cases/${encodeURIComponent(id)}/progress`),
    enabled,
  })
}

export function useApprovals() {
  return useQuery({ queryKey: keys.approvals, queryFn: () => api<ApprovalRow[]>('/api/approvals'), refetchInterval: 30_000 })
}

/** After any change to a case: refetch it, the list and the approvals badge. */
function useInvalidateCase() {
  const client = useQueryClient()
  return useCallback(
    (id: string) =>
      Promise.all([
        client.invalidateQueries({ queryKey: keys.case(id) }),
        client.invalidateQueries({ queryKey: keys.progress(id) }),
        client.invalidateQueries({ queryKey: keys.cases }),
        client.invalidateQueries({ queryKey: keys.approvals }),
        client.invalidateQueries({ queryKey: keys.deadlines }),
      ]),
    [client],
  )
}

/** The text of one PDF or photo, with pictures of its scanned pages. Nothing is stored; the page keeps the text until the case is created. */
export const readFile = (file: File) => api<DocumentRead>('/api/documents/read', { method: 'POST', body: file })

/** Facts found in the papers (one model call). Proposals only: the user accepts each one. */
export function useFindFacts() {
  return useMutation({
    mutationFn: (documents: UploadedDocument[]) => api<FoundFacts>('/api/documents/facts', { method: 'POST', json: { documents } }),
  })
}

export function useCreateCase() {
  const invalidate = useInvalidateCase()
  return useMutation({
    mutationFn: (body: NewCase) => api<Created>('/api/cases', { method: 'POST', json: body }),
    onSuccess: (created) => invalidate(created.id),
  })
}

export function useRetryAssessment(id: string) {
  const invalidate = useInvalidateCase()
  return useMutation({
    mutationFn: () => api<Created>(`/api/cases/${encodeURIComponent(id)}/retry`, { method: 'POST' }),
    onSuccess: () => invalidate(id),
  })
}

export function useDeadlines() {
  return useQuery({ queryKey: keys.deadlines, queryFn: () => api<DeadlineRow[]>('/api/deadlines') })
}

/** How email reminders are set up, what the next daily run would send, and the last ones sent. */
export function useReminders() {
  return useQuery({ queryKey: keys.reminders, queryFn: () => api<ReminderSetup>('/api/reminders') })
}

/** Send a test email to the reminder address (records nothing). */
export function useSendTestEmail() {
  return useMutation({ mutationFn: () => api<EmailSent>('/api/reminders/test', { method: 'POST' }) })
}

const casePath = (id: string) => `/api/cases/${encodeURIComponent(id)}`

/** Record something that happened. A refused event comes back with last_error (nothing recorded). */
export function useRecordEvent(id: string) {
  const invalidate = useInvalidateCase()
  return useMutation({
    mutationFn: (event: EventIn) => api<Lifecycle>(`${casePath(id)}/events`, { method: 'POST', json: event }),
    onSuccess: () => invalidate(id),
  })
}

export function useRecheck(id: string) {
  const invalidate = useInvalidateCase()
  return useMutation({
    mutationFn: () => api<Lifecycle>(`${casePath(id)}/check`, { method: 'POST' }),
    onSuccess: () => invalidate(id),
  })
}

/** Read the insurer's reply. Nothing is recorded: the user confirms the proposed event. */
export function useReadReply(id: string) {
  const invalidate = useInvalidateCase()
  return useMutation({
    mutationFn: (text: string) => api<ReplyReading>(`${casePath(id)}/reply`, { method: 'POST', json: { text } }),
    onSuccess: () => invalidate(id),     // the letter is kept with the case, so its quotes can be shown
  })
}

export function useApproveDraft(id: string, kind: DraftKind) {
  const invalidate = useInvalidateCase()
  return useMutation({
    mutationFn: () => api<Lifecycle>(`${casePath(id)}/drafts/${kind}/approve`, { method: 'POST' }),
    onSuccess: () => invalidate(id),
  })
}

export function useReviseDraft(id: string, kind: DraftKind) {
  const invalidate = useInvalidateCase()
  return useMutation({
    mutationFn: (note: string) => api<Lifecycle>(`${casePath(id)}/drafts/${kind}/revise`, { method: 'POST', json: { note } }),
    onSuccess: () => invalidate(id),
  })
}

export { useInvalidateCase }

/** Sign in with the app's password. The API sets an http-only cookie; cached data is dropped. */
export function useSignIn() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (password: string) => api<null>('/api/login', { method: 'POST', json: { password } satisfies LoginIn }),
    onSuccess: () => queryClient.clear(),
  })
}

export function useSignOut() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => api<null>('/api/logout', { method: 'POST' }),
    onSuccess: () => queryClient.clear(),
  })
}
