// The case page's tabs, and which tab holds each section a link can point at (#record, #deadlines, ...).

export type CaseTab = 'overview' | 'evidence' | 'debate' | 'letters' | 'activity' | 'facts'

export const CASE_TABS: { key: CaseTab; label: string }[] = [
  { key: 'overview', label: 'Overview' },
  { key: 'evidence', label: 'Evidence' },
  { key: 'debate', label: 'Debate' },
  { key: 'letters', label: 'Letters & record' },
  { key: 'activity', label: 'Agent activity' },
  { key: 'facts', label: 'Case facts' },
]

// Section ids inside each tab. Links elsewhere use these (the draft page's #record, the deadlines page's
// #deadlines, the primary action's #decision), so they must keep working.
const SECTION_TAB: Record<string, CaseTab> = {
  decision: 'overview',
  record: 'letters',
  deadlines: 'letters',
  documents: 'letters',
  agents: 'activity',
}

const isTab = (key: string): key is CaseTab => CASE_TABS.some((t) => t.key === key)

/** For a URL hash (without '#'): the tab to show, and the section to scroll to (none when the hash names a tab). */
export function fromHash(hash: string): { tab: CaseTab; scrollTo?: string } | null {
  if (!hash) return null
  if (isTab(hash)) return { tab: hash }
  const tab = SECTION_TAB[hash]
  return tab ? { tab, scrollTo: hash } : null
}
