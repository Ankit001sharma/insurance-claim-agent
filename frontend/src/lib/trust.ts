import { FileSearch, Scale, UserCheck } from 'lucide-react'

/** The three promises shown on the sign-in and welcome pages (CLAUDE.md rules 1, 2 and the human approval). */
export const TRUST_POINTS = [
  { icon: FileSearch, title: 'Every claim is cited', text: 'Every claim in a letter is cited: document, page and the exact words.' },
  { icon: Scale, title: 'Dates in code, not AI', text: 'Dates, deadlines and amounts are worked out by code, not by the AI.' },
  { icon: UserCheck, title: 'You approve every letter', text: 'You approve every letter and send it yourself.' },
]

/** The sample case on the public /demo page (scripts/make_demo_case.py makes it first, so it is CF-0001). */
export const SAMPLE_CASE_URL = '/demo/cases/CF-0001'
