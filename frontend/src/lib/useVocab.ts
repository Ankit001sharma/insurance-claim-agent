import { useRules } from '../api/queries'
import { words } from './labels'

/** Plain words for grounds, rules and medical points, from GET /api/rules (ids as words until it loads). */
export function useVocab() {
  const rules = useRules().data
  const grounds = { ...rules?.patient_grounds, ...rules?.insurer_grounds }
  return {
    ground: (id: string) => grounds[id] ?? words(id),
    policyRule: (id: string) => rules?.policy_rules[id] ?? words(id),
    point: (id: string) => capitalise(rules?.medical_points[id] ?? words(id)),
    deadlineRule: (id: string) => rules?.deadline_rules[id]?.says ?? words(id),
    helpsPatient: (id: string) => Boolean(rules?.patient_grounds[id]),
  }
}

function capitalise(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}
