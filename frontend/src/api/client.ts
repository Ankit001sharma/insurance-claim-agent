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

/** Words for errors the API gives no message for. */
function plainMessage(status: number): string[] {
  if (status >= 500) return ['Something went wrong on the server. Try again in a minute.']
  if (status === 404) return ['That could not be found. It may have been removed.']
  return []
}

/** Answers requests without the network (the /demo sample: frontend/src/demo/). Throws ApiError to refuse one. */
export type OfflineApi = (path: string, method: string) => unknown

let offline: OfflineApi | null = null

/** From now on, every api() call is answered by `handler` and nothing is fetched. */
export function serveOffline(handler: OfflineApi) {
  offline = handler
}

let signedOut = false

/** After signing out: a fresh sign-in page, so nothing of this advisor's stays in memory. The next person to sign
 *  in may be someone else, so they are not sent back to this page. */
export function leaveAfterSignOut() {
  signedOut = true
  window.location.assign('/login')
}

// The browser's Back button can bring the old page back as it was, with its data: load it again instead.
window.addEventListener('pageshow', (e) => {
  if (e.persisted && signedOut) window.location.reload()
})

/** The API answers 401 when a password is set and this browser is not signed in. */
export function goToSignIn() {
  if (offline || signedOut || window.location.pathname === '/login') return
  const next = window.location.pathname + window.location.search + window.location.hash
  window.location.assign(`/login?next=${encodeURIComponent(next)}`)
}

export async function api<T>(path: string, init?: RequestInit & { json?: unknown }): Promise<T> {
  const { json, ...rest } = init ?? {}
  if (offline) return offline(path, (rest.method ?? 'GET').toUpperCase()) as T
  const response = await fetch(path, {
    ...rest,
    headers: { Accept: 'application/json', ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  })
  const body: unknown = await response.json().catch(() => null)
  if (response.status === 401 && path !== '/api/login') goToSignIn()
  if (!response.ok) {
    const messages = readDetail(body)
    throw new ApiError(response.status, messages.length ? messages : plainMessage(response.status))
  }
  return body as T
}
