// TanStack Query hooks. Cache keys: ["cases"], ["case", id], ["approvals"], ["health"].
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback } from 'react'
import { api } from './client'
import type { ApprovalRow, CaseDetail, CaseSummary, Created, Health, NewCase, ProgressRow } from './types'

export const keys = {
  cases: ['cases'] as const,
  case: (id: string) => ['case', id] as const,
  progress: (id: string) => ['progress', id] as const,
  approvals: ['approvals'] as const,
  health: ['health'] as const,
}

export function useHealth() {
  return useQuery({ queryKey: keys.health, queryFn: () => api<Health>('/api/health'), staleTime: 60_000 })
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
      ]),
    [client],
  )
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

export { useInvalidateCase }
