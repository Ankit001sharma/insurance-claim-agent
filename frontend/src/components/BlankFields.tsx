import { blankLabel } from '../lib/blanks'

type Props = { blanks: string[]; values: Record<string, string>; onChange: (blank: string, value: string) => void }

/** Fill-ins for the blanks. They stay in this browser tab: they are never sent to the server. */
export function BlankFields({ blanks, values, onChange }: Props) {
  if (blanks.length === 0) return null
  return (
    <section aria-labelledby="blanks-title" className="rounded-card bg-white shadow-card p-4">
      <h2 id="blanks-title" className="font-semibold">Fill in before sending</h2>
      <p className="mt-1 text-xs text-muted">These stay in this browser tab only; they are not saved or sent anywhere.</p>
      <div className="mt-3 flex flex-col gap-3">
        {blanks.map((blank) => {
          const id = `blank-${blank.slice(1, -1).toLowerCase().replace(/\W+/g, '-')}`
          return (
            <div key={blank}>
              <label htmlFor={id} className="text-sm font-medium">{blankLabel(blank)}</label>
              <input
                id={id}
                value={values[blank] ?? ''}
                onChange={(e) => onChange(blank, e.target.value)}
                className="mt-1 block min-h-11 w-full rounded-lg border border-line-strong bg-white px-3 focus:border-accent"
              />
            </div>
          )
        })}
      </div>
    </section>
  )
}
