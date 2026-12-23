import { useMemo, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { readFile, useCreateCase, useFindFacts, useHealth } from '../api/queries'
import type { FoundFact } from '../api/types'
import { DoctorAdvisedField } from '../components/DoctorAdvisedField'
import { ErrorMessage } from '../components/ErrorMessage'
import { Field } from '../components/Field'
import { FormSection } from '../components/FormSection'
import { FoundFacts } from '../components/FoundFacts'
import { PaperUpload } from '../components/PaperUpload'
import { SourceDrawerProvider } from '../components/SourceDrawerProvider'
import { Spinner } from '../components/Spinner'
import { checkForm, EMPTY_FORM, localToday, toNewCase, type CaseForm, type FormErrors } from '../lib/caseForm'
import { factsFor, guessKind, MAX_PAPERS, toDocuments, toScans, type FactSources, type Paper } from '../lib/papers'
import { usePageTitle } from '../lib/usePageTitle'

export function NewCasePage() {
  usePageTitle('New case')
  const navigate = useNavigate()
  const health = useHealth()
  const create = useCreateCase()
  const [form, setForm] = useState<CaseForm>(EMPTY_FORM)
  const [errors, setErrors] = useState<FormErrors>({})
  const [papers, setPapers] = useState<Paper[]>([])
  const [facts, setFacts] = useState<FoundFact[] | null>(null)
  const [sources, setSources] = useState<FactSources>({})
  const find = useFindFacts()
  const documents = useMemo(() => toDocuments(papers), [papers])
  const scans = useMemo(() => toScans(papers), [papers])
  const today = health.data?.today ?? localToday()

  // Typing over a value that came from a paper drops the link to that paper.
  const put = (field: keyof CaseForm, value: string, source?: FactSources[keyof CaseForm]) => {
    setForm((f) => ({ ...f, [field]: value }))
    setSources((s) => ({ ...s, [field]: source }))
    if (errors[field]) setErrors((e) => ({ ...e, [field]: undefined }))
  }
  const found = (name: keyof CaseForm, label: string) => (
    <FoundFacts label={label} facts={factsFor(facts ?? [], name)} used={sources[name]} onUse={(f) => put(name, f.value, f.citations)} />
  )
  const field = (name: keyof CaseForm) => ({
    id: name,
    value: form[name],
    onChange: (value: string) => put(name, value),
    error: errors[name],
    children: found(name, name.replaceAll('_', ' ')),
  })

  /** Citations number the papers, so any change to them makes the found facts out of date. */
  function changePapers(change: (p: Paper[]) => Paper[]) {
    setPapers(change)
    setFacts(null)
    setSources({})
    find.reset()
  }

  function addPapers(files: File[]) {
    const added = files.slice(0, MAX_PAPERS - papers.length).map((file, i) => ({ file, key: `${Date.now()}-${i}` }))
    changePapers((all) => [
      ...all,
      ...added.map(({ file, key }): Paper => ({ key, name: file.name, kind: guessKind(file.name), pages: [], unreadable: [], scans: [], state: 'reading' })),
    ])
    for (const { file, key } of added) {
      const done = (result: Partial<Paper>) => setPapers((all) => all.map((p) => (p.key === key ? { ...p, ...result } : p)))
      readFile(file).then(
        (r) => done({ state: 'read', pages: r.pages, unreadable: r.unreadable_pages ?? [], scans: r.scans ?? [] }),
        (error: unknown) => done({ state: 'failed', error }),
      )
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const found = checkForm(form, today)
    setErrors(found)
    if (Object.keys(found).length > 0) {
      document.getElementById(Object.keys(found)[0])?.focus()
      return
    }
    const unnamed = papers.find((p) => p.state === 'read' && !p.kind)
    if (unnamed) {
      document.getElementById(`kind-${unnamed.key}`)?.focus()     // it would not be saved with the case
      return
    }
    create.mutate(toNewCase(form, documents, sources), { onSuccess: (created) => navigate(`/cases/${created.id}`) })
  }

  return (
    <SourceDrawerProvider caseText="" documents={documents} scans={scans}>
    <section aria-labelledby="new-case-title">
      <nav aria-label="Breadcrumb" className="mb-2 text-sm text-muted">
        <Link to="/cases" className="hover:underline">Cases</Link> / New case
      </nav>
      <h1 id="new-case-title" className="text-2xl font-bold">New case</h1>
      <p className="mt-1 max-w-prose text-muted">
        Enter what the rejection letter and hospital papers say. The agents will check whether the rejection can be
        contested; you can watch them work.
      </p>
      <p className="mt-2 max-w-prose text-sm text-muted">
        Privacy: what you upload and type is read by Google's Gemini model. Names, phone numbers, email addresses,
        and ID and policy numbers are hidden from it first; medical details are not. Use test papers only for now.
      </p>

      <form onSubmit={submit} noValidate className="mt-6 flex flex-col gap-6">
        <PaperUpload
          papers={papers}
          onAdd={addPapers}
          onChange={(key, kind) => changePapers((all) => all.map((p) => (p.key === key ? { ...p, kind } : p)))}
          onRemove={(key) => changePapers((all) => all.filter((p) => p.key !== key))}
          onFind={() => find.mutate(documents, { onSuccess: (r) => { setFacts(r.facts); setSources({}) } })}
          finding={find.isPending}
          error={find.error}
          found={facts && new Set(facts.map((f) => f.field)).size}
        />

        <FormSection title="Patient">
          <Field
            {...field('patient_name')}
            label="Patient's name"
            hint="Optional. The AI model never sees it: it is hidden wherever it appears in your papers and text."
          />
        </FormSection>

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
              onChange={(value) => put('doctor_advised_admission', value)}
            />
            {found('doctor_advised_admission', 'whether a doctor advised admission')}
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
            disabled={create.isPending || find.isPending || papers.some((p) => p.state === 'reading')}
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
    </SourceDrawerProvider>
  )
}
