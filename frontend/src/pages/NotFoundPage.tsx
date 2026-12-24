import { ButtonLink } from '../components/ui/Button'
import { usePageTitle } from '../lib/usePageTitle'
import { PageHeader } from '../components/ui/PageHeader'

export function NotFoundPage() {
  usePageTitle('Page not found')
  return (
    <section aria-labelledby="not-found-title" className="flex flex-col items-start gap-4">
      <PageHeader id="not-found-title" title="Page not found" description="The link may be old, or the case may have been removed." />
      <ButtonLink to="/cases" variant="secondary">Go to cases</ButtonLink>
    </section>
  )
}
