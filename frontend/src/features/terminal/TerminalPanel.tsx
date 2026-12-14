import { SquareTerminal } from 'lucide-react'

// Stub: replaced by a later task. Keep the exported name and default props.
export function TerminalPanel() {
  return (
    <section className="coming-soon" aria-label="Terminal">
      <SquareTerminal className="size-8 text-primary" />
      <h2 className="accent-gradient-text text-lg font-semibold">Terminal</h2>
      <p className="max-w-sm text-sm text-muted-foreground">A simulated shell into your datasource.</p>
      <span className="eyebrow">coming soon</span>
    </section>
  )
}
