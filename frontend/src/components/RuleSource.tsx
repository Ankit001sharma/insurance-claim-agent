import { useRules } from '../api/queries'
import { CitationChip } from './CitationChip'

/** A deadline rule in words, with its source: the passage (opens the drawer) or a note when it is not indexed. */
export function RuleSource({ rule }: { rule?: string | null }) {
  const rules = useRules().data
  if (!rule) return null
  const r = rules?.deadline_rules[rule]
  if (!r) return <p className="text-xs text-muted">Rule: {rule}</p>
  return (
    <div className="mt-1 flex flex-col gap-1 text-xs">
      <p className="text-muted">{r.says}</p>
      {r.chunk_id && r.quote ? (
        <CitationChip citation={{ chunk_id: r.chunk_id, quote: r.quote }} />
      ) : (
        <p className="text-chip-amber">Not in the document index{r.source_note ? `: ${r.source_note}` : '.'}</p>
      )}
    </div>
  )
}
