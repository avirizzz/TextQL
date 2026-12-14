import { Waypoints } from 'lucide-react'

// Stub: replaced by a later task. Keep the exported name and default props.
export function TracePanel() {
  return (
    <section className="coming-soon" aria-label="Agent trace">
      <Waypoints className="size-8 text-primary" />
      <h2 className="accent-gradient-text text-lg font-semibold">Agent trace</h2>
      <p className="max-w-sm text-sm text-muted-foreground">Every node, tool call and retry of the agent run.</p>
      <span className="eyebrow">coming soon</span>
    </section>
  )
}
