import type { Draft } from '../api/types'
import { CitationChip } from './CitationChip'
import { LetterBlock } from './LetterBlock'

/** The whole letter as it will be sent, on a sheet of paper, with each checked paragraph's sources under it. */
export function DraftLetter({ draft, values }: { draft: Draft; values: Record<string, string> }) {
  const byText = new Map((draft.paragraphs ?? []).map((p) => [p.text.trim(), p]))
  const blocks = draft.text.split(/\n\s*\n/)
  return (
    <div className="mx-auto w-full max-w-3xl rounded-sm bg-white px-5 py-8 font-serif text-base leading-relaxed text-ink shadow-raised ring-1 ring-line sm:px-10 md:px-14 md:py-14">
      {blocks.map((block, i) => {
        const paragraph = byText.get(block.trim())
        return (
          <div key={i} className={paragraph ? '-mx-3 mb-5 rounded-lg px-3 py-1 transition-colors hover:bg-page' : 'mb-5'}>
            <p className="whitespace-pre-wrap">
              <LetterBlock text={block} values={values} />
            </p>
            {paragraph && paragraph.citations.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1 font-sans" aria-label="Sources for this paragraph">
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
