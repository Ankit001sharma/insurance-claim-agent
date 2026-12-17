import { Link } from 'react-router-dom'
import { useVocab } from '../lib/useVocab'

/** A deadline rule's id as a link to the rules library, with the rule's words on hover. */
export function RuleLink({ rule }: { rule?: string | null }) {
  const vocab = useVocab()
  if (!rule) return null
  return (
    <Link to={`/rules#${rule}`} title={vocab.deadlineRule(rule)} className="inline-flex min-h-8 items-center text-xs font-medium text-accent underline">
      Rule: {rule.replaceAll('_', ' ')}
    </Link>
  )
}
