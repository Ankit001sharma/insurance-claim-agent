// Papers uploaded on the New case page, and the facts found in them.
import type { DocumentKind, FactCitation, FoundFact, Scan, UploadedDocument } from '../api/types'
import type { CaseForm } from './caseForm'

export const MAX_PAPERS = 10

/** File types the API reads (backend/api/routes/documents.py). */
export const PAPER_TYPES = ['application/pdf', 'image/jpeg', 'image/png', 'image/webp']

export const PAPER_KINDS: Record<DocumentKind, string> = {
  rejection_letter: 'Rejection letter',
  discharge_summary: 'Discharge summary',
  hospital_bill: 'Hospital bill',
  doctor_note: 'Doctor’s note or certificate',
  other: 'Other hospital paper',
}

/** A chosen file: being read, read, or refused. `kind` is empty until the user says what it is. */
export type Paper = {
  key: string
  name: string
  kind: DocumentKind | ''
  pages: UploadedDocument['pages']
  unreadable: number[]
  scans: Scan[]          // pictures of its scanned pages: only in this browser tab, never sent back or stored
  state: 'reading' | 'read' | 'failed'
  error?: unknown
}

export type FactSources = Partial<Record<keyof CaseForm, FactCitation[]>>

/** A first guess from the file's name; the user can change it. */
export function guessKind(name: string): DocumentKind | '' {
  const n = name.toLowerCase()
  if (/reject|repudiat|denial/.test(n)) return 'rejection_letter'
  if (/discharge/.test(n)) return 'discharge_summary'
  if (/bill|invoice/.test(n)) return 'hospital_bill'
  if (/prescription|certificate/.test(n)) return 'doctor_note'
  return ''
}

/** The papers that were read and named, in the order citations number them ("upload:1" is the first). */
export function toDocuments(papers: Paper[]): UploadedDocument[] {
  return papers.flatMap((p) => (p.state === 'read' && p.kind ? [{ name: p.name, kind: p.kind, pages: p.pages }] : []))
}

/** Pictures by document, named as citations name them ("upload:1"). */
export function toScans(papers: Paper[]): Record<string, Scan[]> {
  const used = papers.filter((p) => p.state === 'read' && p.kind)
  return Object.fromEntries(used.map((p, i) => [`upload:${i + 1}`, p.scans]))
}

export const factsFor = (facts: FoundFact[], field: keyof CaseForm) => facts.filter((f) => f.field === field)
