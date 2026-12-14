import { LayoutPanelTop } from 'lucide-react'

// Stub: replaced by a later task. Keep the exported name and default props.
export function WorkbenchPanel() {
  return (
    <section className="coming-soon" aria-label="Workbench">
      <LayoutPanelTop className="size-8 text-primary" />
      <h2 className="accent-gradient-text text-lg font-semibold">Workbench</h2>
      <p className="max-w-sm text-sm text-muted-foreground">SQL editor, results, charts, schema and terminal.</p>
      <span className="eyebrow">coming soon</span>
    </section>
  )
}
