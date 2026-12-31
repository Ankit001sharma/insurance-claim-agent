import { useMemo, useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { readFile, useClients, useCreateCase, useFindFacts, useHealth } from '../api/queries'
import type { FoundFact } from '../api/types'
import { ClientSection } from '../components/ClientSection'
import { DoctorAdvisedField } from '../components/DoctorAdvisedField'
import { ErrorMessage } from '../components/ErrorMessage'
import { Field } from '../components/Field'
import { FormSection } from '../components/FormSection'
import { FormIndex } from '../components/FormIndex'
import { FoundFacts } from '../components/FoundFacts'
import { PaperUpload } from '../components/PaperUpload'
import { SourceDrawerProvider } from '../components/SourceDrawerProvider'
import { Spinner } from '../components/Spinner'
import { checkForm, EMPTY_FORM, FORM_SECTIONS, localToday, sectionState, toNewCase, type CaseForm, type FormErrors } from '../lib/caseForm'
import { factsFor, guessKind, MAX_PAPERS, toDocuments, toScans, type FactSources, type Paper } from '../lib/papers'
import { usePageTitle } from '../lib/usePageTitle'
import { ButtonLink } from '../components/ui/Button'
import { buttonClass } from '../lib/ui'
import { PageHeader } from '../components/ui/PageHeader'

export function NewCasePage() {
  usePageTitle('New case')
  const navigate = useNavigate()
  const health = useHealth()
  const create = useCreateCase()
  const [params] = useSearchParams()
  const clients = useClients()
  const [picked, setPicked] = useState(params.get('client') ?? '')
  const [consent, setConsent] = useState<string | null>(null)
  const [clientErrors, setClientErrors] = useState<{ client?: string; consent?: string }>({})
  // An id in the address that is not one of the advisor's own clients counts as nothing chosen.
  const clientId = clients.data?.some((c) => c.id === picked && c.mine) ? picked : ''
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

  function pickClient(id: string) {
    setPicked(id)
    setConsent(null)     // it was another client's
    setClientErrors((e) => ({ ...e, client: undefined }))
  }

  function addPapers(files: File[]) {
    if (!clientId || !consent) return
    const added = files.slice(0, MAX_PAPERS - papers.length).map((file, i) => ({ file, key: `${Date.now()}-${i}` }))
    changePapers((all) => [
      ...all,
      ...added.map(({ file, key }): Paper => ({ key, name: file.name, kind: guessKind(file.name), pages: [], unreadable: [], scans: [], state: 'reading' })),
    ])
    for (const { file, key } of added) {
      const done = (result: Partial<Paper>) => setPapers((all) => all.map((p) => (p.key === key ? { ...p, ...result } : p)))
      readFile(file, consent).then(
        (r) => done({ state: 'read', pages: r.pages, unreadable: r.unreadable_pages ?? [], scans: r.scans ?? [] }),
        (error: unknown) => done({ state: 'failed', error }),
      )
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const found = checkForm(form, today)
    setErrors(found)
    setClientErrors({
      client: clientId ? undefined : 'Choose the client, or add one.',
      consent: consent ? undefined : 'Tick this once your client has agreed.',
    })
    if (!clientId || !consent) {
      const first = clientId ? 'consent' : document.getElementById('client_id') ? 'client_id' : 'client_name'
      document.getElementById(first)?.focus()
      return
    }
    if (Object.keys(found).length > 0) {
      document.getElementById(Object.keys(found)[0])?.focus()
      return
    }
    const unnamed = papers.find((p) => p.state === 'read' && !p.kind)
    if (unnamed) {
      document.getElementById(`kind-${unnamed.key}`)?.focus()     // it would not be saved with the case
      return
    }
    create.mutate(toNewCase(form, clientId, consent, documents, sources), { onSuccess: (created) => navigate(`/cases/${created.id}`) })
  }

  const clientState = clientErrors.client || clientErrors.consent ? ('error' as const) : clientId && consent ? ('done' as const) : ('todo' as const)
  const index = [
    { id: 'section-client', title: 'Client', state: clientState },
    { id: 'papers', title: 'Your papers', state: papers.some((p) => p.state === 'read') ? ('done' as const) : ('optional' as const) },
    ...FORM_SECTIONS.map((sec) => ({ id: `section-${sec.key}`, title: sec.title, state: sectionState(form, errors, sec.fields) })),
  ]
  const title = (key: string) => FORM_SECTIONS.find((sec) => sec.key === key)?.title ?? key

  return (
    <SourceDrawerProvider caseText="" documents={documents} scans={scans}>
    <section aria-labelledby="new-case-title">
      <PageHeader
        id="new-case-title"
        title="New case"
        crumbs={[{ label: 'Cases', to: '/cases' }]}
        description={
          <>
            <p>
              Enter what the rejection letter and hospital papers say. The agents will check whether the rejection can be
              contested; you can watch them work.
            </p>
            <p className="mt-2 text-sm">
              Privacy: what you upload and type is read by Google's Gemini model. Names, phone numbers, email addresses,
              and ID and policy numbers are hidden from it first; medical details are not. Use test papers only for now.
            </p>
          </>
        }
      />

      <div className="mt-8 grid gap-8 lg:grid-cols-[13rem_minmax(0,1fr)]">
      <aside className="hidden lg:block">
        <div className="sticky top-4">
          <FormIndex items={index} />
        </div>
      </aside>
      <form onSubmit={submit} noValidate className="flex min-w-0 flex-col gap-6">
        <ClientSection
          clientId={clientId}
          onClient={pickClient}
          consent={consent}
          onConsent={(version) => { setConsent(version); setClientErrors((e) => ({ ...e, consent: undefined })) }}
          errors={clientErrors}
        />
        <PaperUpload
          papers={papers}
          allowed={Boolean(clientId && consent)}
          onAdd={addPapers}
          onChange={(key, kind) => changePapers((all) => all.map((p) => (p.key === key ? { ...p, kind } : p)))}
          onRemove={(key) => changePapers((all) => all.filter((p) => p.key !== key))}
          onFind={() => consent && find.mutate({ client_id: clientId, consent: { agreed: true, version: consent }, documents }, { onSuccess: (r) => { setFacts(r.facts); setSources({}) } })}
          finding={find.isPending}
          error={find.error}
          found={facts && new Set(facts.map((f) => f.field)).size}
        />

        <div className="flex items-center gap-4 text-sm text-muted" aria-hidden="true">
          <span className="h-px flex-1 bg-line-strong" />
          or type it in below
          <span className="h-px flex-1 bg-line-strong" />
        </div>

        <FormSection id="section-patient" title={title('patient')}>
          <Field
            {...field('patient_name')}
            label="Patient's name"
            hint="Optional. The AI model never sees it: it is hidden wherever it appears in your papers and text."
          />
        </FormSection>

        <FormSection id="section-insurer" title={title('insurer')}>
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

        <FormSection id="section-stay" title={title('stay')} hint="The length of stay is worked out for you from these dates and hours.">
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

        <FormSection id="section-claim" title={title('claim')}>
          <Field {...field('amount_claimed_inr')} label="Amount claimed (rupees)" type="number" inputMode="decimal" min="0" />
        </FormSection>

        <FormSection id="section-sides" title={title('sides')}>
          <Field {...field('insurer_argument')} label="What the insurer says" multiline wide hint="Anything beyond the rejection reason, if the insurer said more." />
          <Field {...field('complainant_argument')} label="What the patient says" required multiline wide hint="Why you think the claim should be paid." />
        </FormSection>

        {create.isError && <ErrorMessage error={create.error} />}
        {(clientErrors.client || clientErrors.consent || Object.keys(errors).some((k) => errors[k as keyof CaseForm])) && (
          <p role="alert" className="text-sm text-chip-red">Some fields need attention (marked in red).</p>
        )}

        <div className="flex flex-wrap gap-3">
          <button
            type="submit"
            disabled={create.isPending || find.isPending || papers.some((p) => p.state === 'reading')}
            className={buttonClass()}
          >
            {create.isPending && <Spinner label="Creating case" />}
            Create case and assess
          </button>
          <ButtonLink to="/cases" variant="secondary">
            Cancel
          </ButtonLink>
        </div>
      </form>
      </div>
    </section>
    </SourceDrawerProvider>
  )
}
