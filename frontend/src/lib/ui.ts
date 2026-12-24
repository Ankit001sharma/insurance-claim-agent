// Shared class strings for the design primitives (components/ui/). Styling only.

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger'
export type ButtonSize = 'md' | 'sm'

const BASE =
  'inline-flex min-h-11 items-center justify-center gap-2 rounded-[10px] font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60'
const SIZES: Record<ButtonSize, string> = { md: 'px-4', sm: 'px-3 text-sm' }
const VARIANTS: Record<ButtonVariant, string> = {
  primary: 'bg-accent text-white shadow-sm hover:bg-accent-strong',
  secondary: 'border border-line-strong bg-white text-ink hover:bg-page',
  ghost: 'text-accent-strong hover:bg-accent-tint',
  danger: 'bg-chip-red text-white hover:bg-red-900',
}

/** Classes for anything that looks like a button: <button>, <Link> or <a>. */
export function buttonClass(variant: ButtonVariant = 'primary', size: ButtonSize = 'md', extra = ''): string {
  return `${BASE} ${SIZES[size]} ${VARIANTS[variant]} ${extra}`.trim()
}

/** A white card on the paper background. */
export const CARD = 'rounded-card bg-white shadow-card'

/** Props for the panel a tab of <Tabs id=...> controls. */
export function tabPanel(id: string, key: string) {
  return { id: `${id}-panel-${key}`, role: 'tabpanel', 'aria-labelledby': `${id}-tab-${key}` } as const
}
