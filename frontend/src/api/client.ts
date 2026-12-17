// The one place that calls fetch. Errors carry the HTTP status and the API's message.

export class ApiError extends Error {
  status: number
  messages: string[]

  constructor(status: number, messages: string[]) {
    super(messages.join(' ') || `Request failed (${status})`)
    this.status = status
    this.messages = messages
  }
}

type ValidationItem = { loc?: (string | number)[]; msg?: string }

/** FastAPI sends {detail: "text"} or, for invalid bodies, {detail: [{loc, msg}, ...]}. */
function readDetail(body: unknown): string[] {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return [detail]
  if (Array.isArray(detail)) {
    return detail.map((d: ValidationItem) => {
      const where = (d.loc ?? []).filter((p) => p !== 'body').join(' > ')
      const msg = (d.msg ?? 'invalid').replace(/^Value error, /, '')
      return where ? `${where}: ${msg}` : msg
    })
  }
  return []
}

export async function api<T>(path: string, init?: RequestInit & { json?: unknown }): Promise<T> {
  const { json, ...rest } = init ?? {}
  const response = await fetch(path, {
    ...rest,
    headers: { Accept: 'application/json', ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  })
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(response.status, readDetail(body))
  return body as T
}
