import { usePageTitle } from '../lib/usePageTitle'
import { PageHeader } from '../components/ui/PageHeader'

export function ComingSoon({ title, what }: { title: string; what: string }) {
  usePageTitle(title)
  return (
    <section aria-labelledby="soon-title">
      <PageHeader id="soon-title" title={title} crumbs={[{ label: 'Settings', to: '/settings' }]} />
      <div className="mt-6 rounded-card border border-dashed border-line-strong bg-white/70 p-8 text-center">
        <p className="font-semibold">Coming later</p>
        <p className="mt-1 text-muted">{what}</p>
      </div>
    </section>
  )
}
