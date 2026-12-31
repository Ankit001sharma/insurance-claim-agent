import { FileSearch, LockKeyhole, Scale, UserCheck } from 'lucide-react'

/** The three promises shown on the sign-in and welcome pages (CLAUDE.md rules 1, 2 and the human approval).
 * Written for the advisor (an insurance advisor, POSP or broker) working on a client's claim. */
export const TRUST_POINTS = [
  {
    icon: FileSearch, title: 'Every claim is cited',
    text: "Every point in a letter cites your client's papers, the policy or the rules: document, page and exact words.",
  },
  {
    icon: Scale, title: 'Dates and amounts by code',
    text: 'Dates, deadlines and amounts are worked out by code, not by the AI.',
  },
  {
    icon: UserCheck, title: 'You approve and send',
    text: 'You approve every letter and send it yourself. Nothing goes to the insurer without you.',
  },
]

/** What the AI is not shown (backend/core/privacy.py hides these before every model call). */
export const PRIVACY_POINT = {
  icon: LockKeyhole,
  text: "Your clients' papers stay private: names and IDs are hidden from the AI.",
}

/** The sample case on the public /demo page (scripts/make_demo_case.py makes it first, so it is CF-0001). */
export const SAMPLE_CASE_URL = '/demo/cases/CF-0001'
