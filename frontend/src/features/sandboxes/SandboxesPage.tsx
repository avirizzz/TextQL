import { Boxes } from 'lucide-react'

// Stub: replaced by a later task. Keep the exported name and default props.
export function SandboxesPage() {
  return (
    <section className="coming-soon m-4" aria-label="Sandboxes">
      <Boxes className="size-8 text-primary" />
      <h2 className="accent-gradient-text text-lg font-semibold">Sandboxes</h2>
      <p className="max-w-sm text-sm text-muted-foreground">Writable copies of your data with snapshots and restore.</p>
      <span className="eyebrow">coming soon</span>
    </section>
  )
}
