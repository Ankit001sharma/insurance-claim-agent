import type { ChangeEvent, ReactNode } from 'react'

type Props = {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
  error?: string
  hint?: string
  required?: boolean
  type?: 'text' | 'date' | 'number' | 'tel' | 'email'
  multiline?: boolean
  wide?: boolean
  max?: string
  min?: string
  inputMode?: 'decimal' | 'numeric'
  children?: ReactNode
}

const INPUT =
  'mt-1 block w-full rounded-lg border bg-white px-3 py-2 min-h-11 text-ink placeholder:text-muted focus:border-accent'

export function Field({ id, label, value, onChange, error, hint, required, type = 'text', multiline, wide, max, min, inputMode, children }: Props) {
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') || undefined
  const common = {
    id,
    name: id,
    value,
    required,
    'aria-invalid': error ? true : undefined,
    'aria-describedby': describedBy,
    className: `${INPUT} ${error ? 'border-chip-red' : 'border-line-strong'}`,
    onChange: (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => onChange(e.target.value),
  }
  return (
    <div className={wide ? 'md:col-span-2' : undefined}>
      <label htmlFor={id} className="text-sm font-medium">
        {label}
        {!required && <span className="font-normal text-muted"> (optional)</span>}
      </label>
      {multiline ? <textarea rows={3} {...common} /> : <input type={type} max={max} min={min} inputMode={inputMode} step={type === 'number' ? 'any' : undefined} {...common} />}
      {hint && (
        <p id={`${id}-hint`} className="mt-1 text-xs text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="mt-1 text-sm text-chip-red">
          {error}
        </p>
      )}
      {children}
    </div>
  )
}
