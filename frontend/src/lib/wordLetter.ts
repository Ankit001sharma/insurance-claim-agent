// The approved letter as a Word file, made in the browser: the blanks the user filled in never leave this tab.
// Blocks of the letter (separated by an empty line) become paragraphs, their lines stay together, the subject
// is bold, and any blank still unfilled is highlighted so it is not sent by mistake.
import { BLANK } from './blanks'

const PIECES = /(\[[A-Z][A-Z ]+\])/
const A4 = { width: 11906, height: 16838 }          // twentieths of a point
const MARGIN = 1440                                   // 2.54 cm

export function unfilled(text: string, values: Record<string, string>): string[] {
  return [...new Set(text.match(BLANK) ?? [])].filter((b) => !values[b]?.trim())
}

export async function wordLetter(text: string, values: Record<string, string>, title: string): Promise<Blob> {
  const { AlignmentType, Document, HighlightColor, Packer, Paragraph, TextRun } = await import('docx')
  const paragraphs = text
    .replace(/\r\n/g, '\n')
    .split(/\n\s*\n/)
    .map((block) => {
      const subject = block.startsWith('Subject:')
      const runs = block.split('\n').flatMap((line, i) =>
        line.split(PIECES).filter(Boolean).map((piece, j) => {
          const blank = PIECES.test(piece)
          const value = blank ? values[piece]?.trim() : undefined
          return new TextRun({
            text: blank ? value || piece : piece,
            break: i > 0 && j === 0 ? 1 : undefined,
            bold: subject || (blank && !value),
            highlight: blank && !value ? HighlightColor.YELLOW : undefined,
          })
        }),
      )
      return new Paragraph({ children: runs, spacing: { after: 240 }, alignment: AlignmentType.LEFT })
    })
  const doc = new Document({
    title,
    creator: 'Claim Fighter (drafted; approved and sent by the policyholder)',
    styles: { default: { document: { run: { font: 'Times New Roman', size: 24 } } } },
    sections: [{ properties: { page: { size: A4, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } }, children: paragraphs }],
  })
  return Packer.toBlob(doc)
}
