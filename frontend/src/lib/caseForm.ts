// The new-case form: its fields as typed, the checks that mirror the API's, and the request body.
// The length of stay is NOT worked out here: the backend (backend/rules/stay.py) owns that rule.
import type { NewCase, UploadedDocument } from '../api/types'
import type { FactSources } from './papers'

export type CaseForm = {
  patient_name: string
  insurer: string
  rejection_reason_as_written: string
  rejection_date: string
  admission: string
  discharge: string
  hours_in_hospital: string
  diagnosis: string
  treatment_given: string
  doctor_advised_admission: 'yes' | 'no' | 'unknown'
  amount_claimed_inr: string
  insurer_argument: string
  complainant_argument: string
}

export type FormErrors = Partial<Record<keyof CaseForm, string>>

export const EMPTY_FORM: CaseForm = {
  patient_name: '',
  insurer: '',
  rejection_reason_as_written: '',
  rejection_date: '',
  admission: '',
  discharge: '',
  hours_in_hospital: '',
  diagnosis: '',
  treatment_given: '',
  doctor_advised_admission: 'unknown',
  amount_claimed_inr: '',
  insurer_argument: '',
  complainant_argument: '',
}

const REQUIRED: [keyof CaseForm, string][] = [
  ['insurer', 'Enter the insurer’s name.'],
  ['rejection_reason_as_written', 'Copy the reason from the rejection letter.'],
  ['admission', 'Enter the admission date.'],
  ['discharge', 'Enter the discharge date.'],
  ['diagnosis', 'Enter the diagnosis.'],
  ['complainant_argument', 'Say why you think the claim should be paid.'],
]

/** ISO dates (YYYY-MM-DD) compare correctly as strings. `today` is the API's date. */
export function checkForm(form: CaseForm, today: string): FormErrors {
  const errors: FormErrors = {}
  for (const [field, message] of REQUIRED) if (!form[field].trim()) errors[field] = message
  for (const field of ['admission', 'discharge', 'rejection_date'] as const) {
    if (form[field] && form[field] > today) errors[field] = 'This date is in the future.'
  }
  if (form.admission && form.discharge && form.discharge < form.admission) {
    errors.discharge = 'Discharge cannot be before admission.'
  }
  if (form.rejection_date && form.admission && form.rejection_date < form.admission && !errors.rejection_date) {
    errors.rejection_date = 'The rejection letter cannot be dated before the admission.'
  }
  for (const field of ['hours_in_hospital', 'amount_claimed_inr'] as const) {
    const value = form[field].trim()
    if (value && !(Number(value) >= 0)) errors[field] = 'Enter a number, 0 or more.'
  }
  return errors
}

function numberOrNull(value: string): number | null {
  return value.trim() ? Number(value) : null
}

export function toNewCase(form: CaseForm, clientId: string, consentVersion: string, documents: UploadedDocument[] = [], sources: FactSources = {}): NewCase {
  return {
    client_id: clientId,
    consent: { agreed: true, version: consentVersion },
    patient_name: form.patient_name.trim() || null,
    insurer: form.insurer.trim(),
    rejection_reason_as_written: form.rejection_reason_as_written.trim(),
    rejection_date: form.rejection_date || null,
    facts: {
      admission: form.admission,
      discharge: form.discharge,
      hours_in_hospital: numberOrNull(form.hours_in_hospital),
      diagnosis: form.diagnosis.trim(),
      treatment_given: form.treatment_given.trim(),
      doctor_advised_admission:
        form.doctor_advised_admission === 'unknown' ? null : form.doctor_advised_admission === 'yes',
      amount_claimed_inr: numberOrNull(form.amount_claimed_inr),
    },
    insurer_argument: form.insurer_argument.trim(),
    complainant_argument: form.complainant_argument.trim(),
    documents,
    fact_sources: sources as NewCase['fact_sources'],
  }
}

/** Today in the browser, as YYYY-MM-DD (used only until the API's date has loaded). */
export function localToday(): string {
  const now = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

export type SectionState = 'done' | 'todo' | 'optional' | 'error'

/** The form's sections, in order, with the fields each holds (for the section index beside the form). */
export const FORM_SECTIONS: { key: string; title: string; fields: (keyof CaseForm)[] }[] = [
  { key: 'patient', title: 'Patient', fields: ['patient_name'] },
  { key: 'insurer', title: 'Insurer and rejection', fields: ['insurer', 'rejection_date', 'rejection_reason_as_written'] },
  {
    key: 'stay',
    title: 'Hospital stay',
    fields: ['admission', 'discharge', 'hours_in_hospital', 'diagnosis', 'treatment_given', 'doctor_advised_admission'],
  },
  { key: 'claim', title: 'Claim', fields: ['amount_claimed_inr'] },
  { key: 'sides', title: 'Both sides', fields: ['insurer_argument', 'complainant_argument'] },
]

const REQUIRED_FIELDS = new Set(REQUIRED.map(([field]) => field))

/** Whether a section is filled in: its required fields have something in them (the full check runs on submit).
 *  A section with no required field is "optional" until something is typed in it. */
export function sectionState(form: CaseForm, errors: FormErrors, fields: (keyof CaseForm)[]): SectionState {
  if (fields.some((f) => errors[f])) return 'error'
  const filled = (f: keyof CaseForm) => f !== 'doctor_advised_admission' && form[f].trim() !== ''
  const required = fields.filter((f) => REQUIRED_FIELDS.has(f))
  if (required.length === 0) return fields.some(filled) ? 'done' : 'optional'
  return required.every(filled) ? 'done' : 'todo'
}
