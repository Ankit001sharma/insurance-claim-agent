import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useCreateCase, useHealth } from '../api/queries'
import { DoctorAdvisedField } from '../components/DoctorAdvisedField'
import { ErrorMessage } from '../components/ErrorMessage'
import { Field } from '../components/Field'
import { FormSection } from '../components/FormSection'
import { Spinner } from '../components/Spinner'
import { checkForm, EMPTY_FORM, localToday, toNewCase, type CaseForm, type FormErrors } from '../lib/caseForm'
import { usePageTitle } from '../lib/usePageTitle'

export function NewCasePage() {
  usePageTitle('New case')
  const navigate = useNavigate()
  const health = useHealth()
  const create = useCreateCase()
  const [form, setForm] = useState<CaseForm>(EMPTY_FORM)
  const [errors, setErrors] = useState<FormErrors>({})
  const today = health.data?.today ?? localToday()

  const set = (field: keyof CaseForm) => (value: string) => {
    setForm((f) => ({ ...f, [field]: value }))
    if (errors[field]) setErrors((e) => ({ ...e, [field]: undefined }))
  }
  const field = (name: keyof CaseForm) => ({ id: name, value: form[name], onChange: set(name), error: errors[name] })

  function submit(event: FormEvent) {
    event.preventDefault()
    const found = checkForm(form, today)
    setErrors(found)
    if (Object.keys(found).length > 0) {
      document.getElementById(Object.keys(found)[0])?.focus()
      return
    }
    create.mutate(toNewCase(form), { onSuccess: (created) => navigate(`/cases/${created.id}`) })
  }

  return (
    <section aria-labelledby="new-case-title">
      <nav aria-label="Breadcrumb" className="mb-2 text-sm text-muted">
        <Link to="/cases" className="hover:underline">Cases</Link> / New case
      </nav>
      <h1 id="new-case-title" className="text-2xl font-bold">New case</h1>
      <p className="mt-1 max-w-prose text-muted">
        Enter what the rejection letter and hospital papers say. The agents will check whether the rejection can be
        contested; you can watch them work.
      </p>

      <form onSubmit={submit} noValidate className="mt-6 flex flex-col gap-6">
        <FormSection title="Insurer and rejection">
          <Field {...field('insurer')} label="Insurer" required />
          <Field
            {...field('rejection_date')}
            label="Date of the rejection letter"
            type="date"
            max={today}
            hint="Starts the deadlines for your complaint."
          />
          <Field
            {...field('rejection_reason_as_written')}
            label="Rejection reason, as written in the letter"
            required
            multiline
            wide
          />
        </FormSection>

        <FormSection title="Hospital stay" hint="The length of stay is worked out for you from these dates and hours.">
          <Field {...field('admission')} label="Admission date" type="date" max={today} required />
          <Field {...field('discharge')} label="Discharge date" type="date" min={form.admission || undefined} max={today} required />
          <Field
            {...field('hours_in_hospital')}
            label="Hours in hospital, if known"
            type="number"
            inputMode="decimal"
            min="0"
            hint="Leave empty if the papers do not say."
          />
          <Field {...field('diagnosis')} label="Diagnosis" required />
          <Field {...field('treatment_given')} label="Treatment given" multiline wide hint="For example: IV fluids, IV antibiotics, surgery." />
          <div className="md:col-span-2">
            <DoctorAdvisedField
              value={form.doctor_advised_admission}
              onChange={(value) => setForm((f) => ({ ...f, doctor_advised_admission: value }))}
            />
          </div>
        </FormSection>

        <FormSection title="Claim">
          <Field {...field('amount_claimed_inr')} label="Amount claimed (rupees)" type="number" inputMode="decimal" min="0" />
        </FormSection>

        <FormSection title="Both sides">
          <Field {...field('insurer_argument')} label="What the insurer says" multiline wide hint="Anything beyond the rejection reason, if the insurer said more." />
          <Field {...field('complainant_argument')} label="What the patient says" required multiline wide hint="Why you think the claim should be paid." />
        </FormSection>

        {create.isError && <ErrorMessage error={create.error} />}
        {Object.keys(errors).some((k) => errors[k as keyof CaseForm]) && (
          <p role="alert" className="text-sm text-chip-red">Some fields need attention (marked in red).</p>
        )}

        <div className="flex flex-wrap gap-3">
          <button
            type="submit"
            disabled={create.isPending}
            className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-accent px-5 font-semibold text-white hover:bg-chip-blue disabled:opacity-60"
          >
            {create.isPending && <Spinner label="Creating case" />}
            Create case and assess
          </button>
          <Link to="/cases" className="inline-flex min-h-11 items-center rounded-lg border border-line bg-white px-5 font-semibold">
            Cancel
          </Link>
        </div>
      </form>
    </section>
  )
}
