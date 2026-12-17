import type { Draft } from '../api/types'
import { CitationChip } from './CitationChip'
import { LetterBlock } from './LetterBlock'

/** The whole letter as it will be sent, with each checked paragraph's sources beside it. */
export function DraftLetter({ draft, values }: { draft: Draft; values: Record<string, string> }) {
  const byText = new Map((draft.paragraphs ?? []).map((p) => [p.text.trim(), p]))
  const blocks = draft.text.split(/\n\s*\n/)
  return (
    <div className="rounded-card border border-line bg-white p-4 font-serif text-[15px] leading-relaxed md:p-8">
      {blocks.map((block, i) => {
        const paragraph = byText.get(block.trim())
        return (
          <div key={i} className={paragraph ? 'group -mx-2 mb-4 rounded-lg px-2 py-1 hover:bg-page' : 'mb-4'}>
            <p className="whitespace-pre-wrap">
              <LetterBlock text={block} values={values} />
            </p>
            {paragraph && paragraph.citations.length > 0 && (
              <div className="mt-1 flex flex-wrap gap-1 font-sans" aria-label="Sources for this paragraph">
                {paragraph.citations.map((c, j) => (
                  <CitationChip key={j} citation={c} />
                ))}
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}
