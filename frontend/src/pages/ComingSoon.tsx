export function ComingSoon({ title, day, what }: { title: string; day: number; what: string }) {
  return (
    <section aria-labelledby="soon-title">
      <h1 id="soon-title" className="text-2xl font-bold">{title}</h1>
      <div className="mt-6 rounded-card border border-dashed border-line bg-white p-8 text-center">
        <p className="font-semibold">Coming on Day {day}</p>
        <p className="mt-1 text-muted">{what}</p>
      </div>
    </section>
  )
}
