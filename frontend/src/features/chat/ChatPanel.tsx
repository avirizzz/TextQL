import { MessagesSquare } from 'lucide-react'

// Stub: replaced by a later task. Keep the exported name and default props.
export function ChatPanel() {
  return (
    <section className="coming-soon" aria-label="Chat">
      <MessagesSquare className="size-8 text-primary" />
      <h2 className="accent-gradient-text text-lg font-semibold">Chat</h2>
      <p className="max-w-sm text-sm text-muted-foreground">Ask a question in plain English and get verified SQL.</p>
      <span className="eyebrow">coming soon</span>
    </section>
  )
}
