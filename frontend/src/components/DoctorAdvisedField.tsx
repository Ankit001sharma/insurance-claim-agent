import type { CaseForm } from '../lib/caseForm'

const OPTIONS: { value: CaseForm['doctor_advised_admission']; label: string }[] = [
  { value: 'yes', label: 'Yes' },
  { value: 'no', label: 'No' },
  { value: 'unknown', label: 'Not stated' },
]

export function DoctorAdvisedField({ value, onChange }: { value: CaseForm['doctor_advised_admission']; onChange: (v: CaseForm['doctor_advised_admission']) => void }) {
  return (
    <fieldset>
      <legend className="text-sm font-medium">Did a doctor advise admission?</legend>
      <div className="mt-1 flex flex-wrap gap-2">
        {OPTIONS.map((option) => (
          <label
            key={option.value}
            className={`flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border px-3 ${
              value === option.value ? 'border-accent bg-accent-tint text-accent-strong' : 'border-line-strong'
            }`}
          >
            <input
              type="radio"
              name="doctor_advised_admission"
              value={option.value}
              checked={value === option.value}
              onChange={() => onChange(option.value)}
            />
            {option.label}
          </label>
        ))}
      </div>
    </fieldset>
  )
}
