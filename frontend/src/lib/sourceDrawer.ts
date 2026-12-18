import { createContext, useContext } from 'react'
import type { Citation, Scan, UploadedDocument } from '../api/types'

export type SourceDrawerApi = {
  open: (citation: Citation, opener: HTMLElement) => void
  documents: UploadedDocument[]
  scans: Record<string, Scan[]>
}

export const SourceDrawerContext = createContext<SourceDrawerApi | null>(null)

/** Opens the side drawer that shows where a quote comes from. */
export function useSourceDrawer(): SourceDrawerApi {
  const api = useContext(SourceDrawerContext)
  if (!api) throw new Error('useSourceDrawer needs a SourceDrawerProvider')
  return api
}
