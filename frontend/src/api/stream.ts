// Live assessment steps over server-sent events (GET /api/cases/:id/stream).
// The browser reconnects by itself and sends Last-Event-ID, so no step is shown twice.
import type { ProgressRow } from './types'

export type StreamHandlers = {
  onStep: (row: ProgressRow) => void
  onEnd: (outcome: 'done' | 'failed', error: string | null) => void
  onConnectionLost: () => void
}

export function watchAssessment(caseId: string, handlers: StreamHandlers): () => void {
  const source = new EventSource(`/api/cases/${encodeURIComponent(caseId)}/stream`)
  source.addEventListener('step', (e) => handlers.onStep(JSON.parse((e as MessageEvent).data) as ProgressRow))
  for (const outcome of ['done', 'failed'] as const) {
    source.addEventListener(outcome, (e) => {
      source.close()
      const data = JSON.parse((e as MessageEvent).data) as { error: string | null }
      handlers.onEnd(outcome, data.error)
    })
  }
  source.onerror = () => {
    if (source.readyState === EventSource.CLOSED) handlers.onConnectionLost()
  }
  return () => source.close()
}
