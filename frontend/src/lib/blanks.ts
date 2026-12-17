// Blanks the drafter leaves for the user, like [POLICY NUMBER]. Filled in the browser only (never sent to
// the server): what is shown, copied and downloaded uses the values typed in.

export const BLANK = /\[[A-Z][A-Z ]+\]/g

export function fillBlanks(text: string, values: Record<string, string>): string {
  return text.replace(BLANK, (blank) => values[blank]?.trim() || blank)
}

/** "[POLICY NUMBER]" -> "Policy number" */
export function blankLabel(blank: string): string {
  const inner = blank.slice(1, -1).toLowerCase()
  return inner.charAt(0).toUpperCase() + inner.slice(1)
}
