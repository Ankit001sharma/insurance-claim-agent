import { useCallback, useMemo, useRef, useState, type ReactNode } from 'react'
import type { Citation } from '../api/types'
import { SourceDrawerContext } from '../lib/sourceDrawer'
import { SourceDrawer } from './SourceDrawer'

/** Lets any CitationChip inside open the drawer; focus goes back to the chip when it closes. */
type Props = { caseText: string; letters?: Record<string, string>; children: ReactNode }

export function SourceDrawerProvider({ caseText, letters = {}, children }: Props) {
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
  const api = useMemo(() => ({ open }), [open])
  return (
    <SourceDrawerContext.Provider value={api}>
      {children}
      {citation && <SourceDrawer citation={citation} caseText={caseText} letters={letters} onClose={close} />}
    </SourceDrawerContext.Provider>
  )
}
