import { useCallback, useMemo, useRef, useState, type ReactNode } from 'react'
import type { Citation, Scan, UploadedDocument } from '../api/types'
import { SourceDrawerContext } from '../lib/sourceDrawer'
import { SourceDrawer } from './SourceDrawer'

/** Lets any CitationChip inside open the drawer; focus goes back to the chip when it closes. */
const NO_DOCUMENTS: UploadedDocument[] = []
const NO_SCANS: Record<string, Scan[]> = {}

type Props = { caseText: string; letters?: Record<string, string>; documents?: UploadedDocument[]; scans?: Record<string, Scan[]>; children: ReactNode }

export function SourceDrawerProvider({ caseText, letters = {}, documents = NO_DOCUMENTS, scans = NO_SCANS, children }: Props) {
  const [citation, setCitation] = useState<Citation | null>(null)
  const opener = useRef<HTMLElement | null>(null)
  const open = useCallback((c: Citation, from: HTMLElement) => {
    opener.current = from
    setCitation(c)
  }, [])
  const close = useCallback(() => {
    setCitation(null)
    opener.current?.focus()
  }, [])
  const api = useMemo(() => ({ open, documents, scans }), [open, documents, scans])
  return (
    <SourceDrawerContext.Provider value={api}>
      {children}
      {citation && <SourceDrawer citation={citation} caseText={caseText} letters={letters} documents={documents} scans={scans} onClose={close} />}
    </SourceDrawerContext.Provider>
  )
}
