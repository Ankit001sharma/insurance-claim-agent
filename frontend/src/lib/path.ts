// The "path to resolution" stepper: which steps the recorded events show as done. Display only;
// what is allowed next always comes from the API's actions.

export type StepState = 'done' | 'current' | 'upcoming' | 'optional' | 'not_needed'
export type PathStep = { key: string; label: string; state: StepState }

const STEPS = [
  { key: 'complaint', label: 'Complaint to insurer', event: 'complaint_sent' },
  { key: 'bima', label: 'Bima Bharosa (optional)', event: 'bima_bharosa_filed', optional: true },
  { key: 'ombudsman', label: 'Ombudsman', event: 'ombudsman_filed' },
  { key: 'award', label: 'Award', event: 'award_received' },
  { key: 'paid', label: 'Paid', event: 'award_complied' },
]

export function pathSteps(eventKinds: string[], stage: string): PathStep[] {
  const done = new Set(eventKinds)
  const closed = stage.startsWith('closed_')
  if (stage === 'closed_paid') done.add('award_complied')
  const lastDone = Math.max(-1, ...STEPS.map((s, i) => (done.has(s.event) ? i : -1)))
  let currentGiven = closed
  return STEPS.map((s, i) => {
    if (done.has(s.event)) return { key: s.key, label: s.label, state: 'done' }
    if (closed || i < lastDone) return { key: s.key, label: s.label, state: 'not_needed' }
    if (s.optional) return { key: s.key, label: s.label, state: 'optional' }
    if (!currentGiven) {
      currentGiven = true
      return { key: s.key, label: s.label, state: 'current' }
    }
    return { key: s.key, label: s.label, state: 'upcoming' }
  })
}
