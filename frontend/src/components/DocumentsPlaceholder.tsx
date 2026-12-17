import { Panel } from './Panel'

export function DocumentsPlaceholder({ names }: { names: string[] }) {
  return (
    <Panel id="documents" title="Documents">
      {names.length > 0 && (
        <ul className="mb-2 list-disc pl-5 text-sm">
          {names.map((n) => (
            <li key={n}>{n === 'insurer_reply' ? "Insurer's reply (pasted)" : n}</li>
          ))}
        </ul>
      )}
      <p className="text-sm text-muted">Document upload is coming later.</p>
    </Panel>
  )
}
