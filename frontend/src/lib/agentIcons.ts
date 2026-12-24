import {
  BadgeCheck, BookOpen, Bot, Building2, FileInput, Gavel, MessagesSquare, Route, Stethoscope, UserRound, type LucideIcon,
} from 'lucide-react'

const ICONS: Record<string, LucideIcon> = {
  intake: FileInput,
  case_manager: Route,
  policy_research: BookOpen,
  medical_evidence: Stethoscope,
  patient_advocate: UserRound,
  insurer_counsel: Building2,
  rebuttal: MessagesSquare,
  judge: Gavel,
  verify: BadgeCheck,
}

/** Icon for each agent (decorative: the agent's name is always shown next to it). */
export function agentIcon(agent: string): LucideIcon {
  return ICONS[agent] ?? Bot
}
