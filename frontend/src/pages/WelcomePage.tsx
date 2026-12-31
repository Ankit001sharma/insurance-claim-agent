import {
  ArrowRight, BadgeCheck, BookOpen, Building2, CalendarClock, FileText, Gavel, Route, Stethoscope, UserRound,
  type LucideIcon,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { ShieldIcon } from '../components/ShieldIcon'
import { PRIVACY_POINT, SAMPLE_CASE_URL, TRUST_POINTS } from '../lib/trust'
import { CARD, buttonClass } from '../lib/ui'
import { usePageTitle } from '../lib/usePageTitle'

// The public front page, written for insurance advisors, POSPs and brokers (their clients are the
// policyholders). Static: no API calls, so it works for anyone, signed in or not.

type Member = { icon: LucideIcon; name: string; does: string }
const TEAM: { step: string; title: string; members: Member[] }[] = [
  {
    step: '1', title: 'Investigate', members: [
      { icon: BookOpen, name: 'Policy researcher', does: 'Finds the policy clauses and IRDAI rules that apply, with their exact words.' },
      { icon: Stethoscope, name: 'Medical evidence', does: 'Sorts what the records prove from what each side only claims. Facts only, never a medical opinion.' },
    ],
  },
  {
    step: '2', title: 'Argue both sides', members: [
      { icon: UserRound, name: "Policyholder's advocate", does: 'Makes the best cited case for paying the claim.' },
      { icon: Building2, name: "Insurer's counsel", does: 'Makes the best cited case for the rejection, then each answers the other.' },
    ],
  },
  {
    step: '3', title: 'Decide', members: [
      { icon: Gavel, name: 'Judge', does: 'Weighs the debate: worth contesting, or the rejection looks valid.' },
      { icon: BadgeCheck, name: 'Verifier', does: 'Checks every quote against its source and blocks any claim without one.' },
    ],
  },
  {
    step: '4', title: 'See it through', members: [
      { icon: FileText, name: 'Drafter', does: 'Writes each complaint for you to approve and send for your client.' },
      { icon: CalendarClock, name: 'Deadline engine', does: 'Plain code, not AI: every date, deadline and amount.' },
      { icon: Route, name: 'Case manager', does: 'Moves the case from the insurer to Bima Bharosa and the Insurance Ombudsman.' },
    ],
  },
]

const SHOTS = [
  { src: '/screenshots/debate.jpg', title: 'Both sides, argued', text: 'Each side cites the papers; replies and concessions are shown as a thread.' },
  { src: '/screenshots/draft.jpg', title: 'A letter you approve', text: 'Blanks are marked for you to fill in. Nothing is sent for you.' },
]

function Mark() {
  return (
    <p className="flex items-center gap-3">
      <span className="flex size-9 items-center justify-center rounded-[10px] bg-accent text-white">
        <ShieldIcon className="size-5" />
      </span>
      <span className="font-display text-lg font-semibold text-white">Claim Fighter</span>
    </p>
  )
}

export function WelcomePage() {
  usePageTitle("Contest your clients' rejected health claims")
  return (
    <div className="min-h-full bg-page">
      <div className="on-navy bg-sidebar text-sidebar-text">
        <header className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-4 md:px-10">
          <Mark />
          <nav aria-label="Site" className="flex items-center gap-2 text-sm font-semibold">
            <a href={SAMPLE_CASE_URL} className="hidden min-h-11 items-center px-3 text-white hover:underline sm:inline-flex">Sample case</a>
            <Link to="/login" className="inline-flex min-h-11 items-center rounded-[10px] border border-white/25 px-4 text-white hover:bg-white/10">Sign in</Link>
          </nav>
        </header>
        <section aria-labelledby="welcome-title" className="mx-auto grid max-w-6xl items-center gap-10 px-4 pt-8 pb-16 md:px-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] lg:pt-14 lg:pb-24">
          <div>
            <p className="text-sm font-semibold tracking-wide text-sidebar-accent uppercase">
              For insurance advisors, POSPs and brokers
            </p>
            <h1 id="welcome-title" className="mt-3 text-4xl leading-tight text-white md:text-5xl">
              Contest your clients’ rejected health claims
            </h1>
            <p className="mt-4 text-lg font-semibold text-white">
              Starting with rejections for “hospitalisation not required”.
            </p>
            <p className="mt-4 max-w-xl text-lg">
              Add your client’s papers. A team of AI agents investigates the rejection, argues both sides and tells you
              plainly whether it is worth contesting. Then it drafts each complaint for you to approve and keeps every
              deadline, from the insurer to the Insurance Ombudsman.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <a href={SAMPLE_CASE_URL} className={buttonClass('primary', 'md', 'px-5')}>
                See a sample case <ArrowRight aria-hidden="true" className="size-4" />
              </a>
              <Link to="/login" className="inline-flex min-h-11 items-center justify-center rounded-[10px] border border-white/25 px-5 font-semibold text-white hover:bg-white/10">
                Sign in
              </Link>
            </div>
            <p className="mt-4 text-sm text-sidebar-muted">The sample needs no account and uses only synthetic papers.</p>
          </div>
          <figure className="overflow-hidden rounded-card bg-white shadow-raised ring-1 ring-white/10">
            <img
              src="/screenshots/case-overview.jpg"
              alt="A case page: the verdict 'Worth contesting', the claim amount, the time in hospital, and the path from the insurer to the Ombudsman."
              width={1280}
              height={800}
              className="block h-auto w-full"
            />
          </figure>
        </section>
      </div>

      <main className="mx-auto flex max-w-6xl flex-col gap-20 px-4 py-16 md:px-10">
        <section aria-labelledby="team-title">
          <h2 id="team-title" className="text-3xl">How the agent team works</h2>
          <p className="mt-2 max-w-2xl text-muted">
            The agents share one case file. Each step leaves cited work that the next one checks, and you can see all of it.
          </p>
          <ol className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {TEAM.map((stage) => (
              <li key={stage.step} className={`${CARD} flex flex-col p-5`}>
                <p className="flex items-center gap-3">
                  <span aria-hidden="true" className="flex size-8 items-center justify-center rounded-full bg-accent-tint font-semibold text-accent-strong">
                    {stage.step}
                  </span>
                  <span className="font-display text-xl font-semibold">{stage.title}</span>
                </p>
                <ul className="mt-4 flex flex-col gap-4">
                  {stage.members.map(({ icon: Icon, name, does }) => (
                    <li key={name} className="flex gap-3">
                      <Icon aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-accent" strokeWidth={1.75} />
                      <p className="text-sm">
                        <span className="font-semibold">{name}.</span> <span className="text-muted">{does}</span>
                      </p>
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ol>
        </section>

        <section aria-labelledby="trust-title">
          <h2 id="trust-title" className="text-3xl">Built to be checked</h2>
          <ul className="mt-8 grid gap-4 md:grid-cols-3">
            {TRUST_POINTS.map(({ icon: Icon, title, text }) => (
              <li key={title} className={`${CARD} p-5`}>
                <Icon aria-hidden="true" className="size-6 text-accent" strokeWidth={1.75} />
                <p className="mt-3 font-semibold">{title}</p>
                <p className="mt-1 text-muted">{text}</p>
              </li>
            ))}
          </ul>
          <p className="mt-6 flex max-w-2xl items-start gap-3 font-semibold">
            <PRIVACY_POINT.icon aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-accent" strokeWidth={1.75} />
            {PRIVACY_POINT.text}
          </p>
          <p className="mt-4 max-w-2xl text-muted">
            It can also conclude that a rejection looks valid, and says why, so you can give your client an honest answer
            before anyone spends months on a case they would lose.
          </p>
        </section>

        <section aria-labelledby="shots-title">
          <h2 id="shots-title" className="text-3xl">See it on a sample case</h2>
          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            {SHOTS.map((shot) => (
              <figure key={shot.src} className={`${CARD} overflow-hidden`}>
                <img src={shot.src} alt="" width={1280} height={800} loading="lazy" className="block h-auto w-full border-b border-line" />
                <figcaption className="p-5">
                  <p className="font-semibold">{shot.title}</p>
                  <p className="mt-1 text-muted">{shot.text}</p>
                </figcaption>
              </figure>
            ))}
          </div>
          <a href={SAMPLE_CASE_URL} className={buttonClass('primary', 'md', 'mt-8 px-5')}>
            Open the sample case <ArrowRight aria-hidden="true" className="size-4" />
          </a>
        </section>
      </main>

      <footer className="border-t border-line">
        <p className="mx-auto max-w-6xl px-4 py-6 text-sm text-muted md:px-10">
          Not legal advice: you and your client decide what to send. Test data is real Ombudsman awards and synthetic patient papers.
        </p>
      </footer>
    </div>
  )
}
