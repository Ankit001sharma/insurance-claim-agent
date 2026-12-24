// The public sample at /demo: the real app, answered from demo.json (scripts/make_demo_case.py) with no
// network and no sign-in. Every change is refused.
import { FlaskConical } from 'lucide-react'
import App from '../App'
import { ApiError, serveOffline } from '../api/client'
import { showDate } from '../lib/labels'
import bundle from './demo.json'

const ANSWERS = bundle.routes as Record<string, unknown>
const READ_ONLY = 'This is a sample case, so nothing can be changed here. Sign in to work on your own cases.'

serveOffline((path, method) => {
  if (method !== 'GET') throw new ApiError(403, [READ_ONLY])
  const answer = ANSWERS[decodeURIComponent(path.split('?')[0])]
  if (answer === undefined) throw new ApiError(404, ['That is not part of the sample.'])
  return structuredClone(answer)
})

function DemoBanner() {
  return (
    <aside
      aria-label="About this sample"
      className="flex shrink-0 flex-wrap items-center gap-x-4 gap-y-1 border-b border-chip-amber/20 bg-chip-amber-bg px-4 py-2 text-sm text-chip-amber md:px-6"
    >
      <p className="flex min-w-0 flex-[1_1_28rem] items-start gap-2">
        <FlaskConical aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
        <span>
          <strong className="font-semibold">Sample case, synthetic data.</strong>{' '}
          <span className="hidden sm:inline">
            Made-up patient, hospital and insurers, shown as on {showDate(bundle.today)}. The answers come from test
            agents, so some wording is placeholder.{' '}
          </span>
          Nothing here can be changed.
        </span>
      </p>
      <nav aria-label="Leave the sample" className="flex gap-4 font-semibold">
        <a href="/welcome" className="inline-flex min-h-11 items-center underline">About</a>
        <a href="/login" className="inline-flex min-h-11 items-center underline">Sign in</a>
      </nav>
    </aside>
  )
}

export default function DemoApp() {
  return (
    <div className="flex h-full flex-col">
      <DemoBanner />
      <div className="min-h-0 flex-1">
        <App />
      </div>
    </div>
  )
}
