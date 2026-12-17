/** A grey placeholder in the shape of what is coming; screen readers hear "Loading <what>". */
export function Loading({ what, lines = 3 }: { what: string; lines?: number }) {
  const widths = ['w-2/3', 'w-full', 'w-5/6', 'w-3/4', 'w-1/2']
  return (
    <div role="status" className="rounded-card border border-line bg-white p-4 md:p-6">
      <span className="sr-only">Loading {what}…</span>
      <div aria-hidden="true" className="flex animate-pulse flex-col gap-3 motion-reduce:animate-none">
        <div className="h-5 w-1/3 rounded bg-chip-grey-bg" />
        {Array.from({ length: lines }, (_, i) => (
          <div key={i} className={`h-4 rounded bg-chip-grey-bg ${widths[i % widths.length]}`} />
        ))}
      </div>
    </div>
  )
}
