// TanStack Query hooks (cache keys below). Signing in or out drops the whole cache.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback } from 'react'
import { api, leaveAfterSignOut } from './client'
import type { Advisor, AdvisorRow, ApprovalRow, CaseDetail, CaseSummary, ClientDetail, ClientIn, ClientRow, ConsentSentence, Created, DeadlineRow, DocumentRead, DocumentsIn, DraftKind, EmailSent, EventIn, FoundFacts, Health, Lifecycle, LoginIn, NewCase, PasswordChange, ProgressRow, ReminderSetup, ReplyReading, Rules, Source } from './types'

export const keys = {
  cases: ['cases'] as const,
  case: (id: string) => ['case', id] as const,
  progress: (id: string) => ['progress', id] as const,
  clients: ['clients'] as const,
  client: (id: string) => ['clients', id] as const,     // under `clients`, so refetching the list refetches it too
  consent: ['consent'] as const,
  approvals: ['approvals'] as const,
  deadlines: ['deadlines'] as const,
  health: ['health'] as const,
  me: ['me'] as const,
  advisors: ['advisors'] as const,
  reminders: ['reminders'] as const,
  rules: ['rules'] as const,
  source: (chunkId: string) => ['source', chunkId] as const,
}

export function useHealth() {
  return useQuery({ queryKey: keys.health, queryFn: () => api<Health>('/api/health'), staleTime: 60_000 })
}

/** The signed-in advisor (the built-in "Local user" when sign-in is off). */
export function useMe() {
  return useQuery({ queryKey: keys.me, queryFn: () => api<Advisor>('/api/me'), staleTime: 60_000 })
}

/** Every account. Admins only (403 for others). */
export function useAdvisors() {
  return useQuery({ queryKey: keys.advisors, queryFn: () => api<AdvisorRow[]>('/api/advisors') })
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

const clientPath = (id: string) => `/api/clients/${encodeURIComponent(id)}`

/** The advisor's clients (an admin also gets other advisors', with mine: false). */
export function useClients() {
  return useQuery({ queryKey: keys.clients, queryFn: () => api<ClientRow[]>('/api/clients') })
}

export function useClient(id: string) {
  return useQuery({ queryKey: keys.client(id), queryFn: () => api<ClientDetail>(clientPath(id)) })
}

/** Add a client, or replace the details of the one with this id. */
export function useSaveClient(id?: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: ClientIn) =>
      id ? api<ClientRow>(clientPath(id), { method: 'PUT', json: body }) : api<ClientRow>('/api/clients', { method: 'POST', json: body }),
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: keys.clients }),
        client.invalidateQueries({ queryKey: keys.cases }),      // cases show the client's name
        client.invalidateQueries({ queryKey: ['case'] }),
      ]),
  })
}

/** The consent sentence to tick before papers are uploaded. Not cached for long: a new wording must be read. */
export function useConsent() {
  return useQuery({ queryKey: keys.consent, queryFn: () => api<ConsentSentence>('/api/consent') })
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
        client.invalidateQueries({ queryKey: keys.clients }),
        client.invalidateQueries({ queryKey: keys.approvals }),
        client.invalidateQueries({ queryKey: keys.deadlines }),
      ]),
    [client],
  )
}

/** The text of one PDF or photo, with pictures of its scanned pages. Nothing is stored; the page keeps the text until the case is created. */
export const readFile = (file: File, consentVersion: string) =>
  api<DocumentRead>(`/api/documents/read?consent_version=${encodeURIComponent(consentVersion)}`, { method: 'POST', body: file })

/** Facts found in the papers (one model call). Proposals only: the user accepts each one. */
export function useFindFacts() {
  return useMutation({
    mutationFn: (body: DocumentsIn) => api<FoundFacts>('/api/documents/facts', { method: 'POST', json: body }),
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

/** Sign in with an advisor's email and password. The API sets an http-only cookie; cached data is dropped. */
export function useSignIn() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (account: LoginIn) => api<null>('/api/login', { method: 'POST', json: account }),
    onSuccess: () => queryClient.clear(),
  })
}

/** Change your own password. This browser stays signed in; every other one is signed out. */
export function useChangePassword() {
  return useMutation({ mutationFn: (body: PasswordChange) => api<null>('/api/me/password', { method: 'POST', json: body }) })
}

/** Ends the session and leaves for the sign-in page (a full page load, which drops the cache). */
export function useSignOut() {
  return useMutation({
    mutationFn: () => api<null>('/api/logout', { method: 'POST' }),
    onSuccess: leaveAfterSignOut,
  })
}
