import { useState } from 'react'
import { Check, Copy, PlugsConnected } from '@phosphor-icons/react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { ConnStatus } from './ConnStatus'
import { useMcpInfo } from './useMcp'

const BLURB: Record<string, string> = {
  propose_write: 'stages a change for human approval',
  proposal_status: 'checks a staged change',
  ask_textql: 'full agent, read-only',
}

export function ConnectCard() {
  const q = useMcpInfo()
  const [copied, setCopied] = useState(false)
  if (q.isLoading) return <Skeleton className="h-64 rounded-sm" />
  if (!q.data) return null
  const text = JSON.stringify(q.data.config, null, 2)
  const copy = () => {
    void navigator.clipboard.writeText(text).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    })
  }
  return (
    <div className="mcp-grid">
      <section className="mcp-card" aria-label="Client config">
        <header className="mcp-card-head">
          <span className="chip gap-1" data-tone="ok"><PlugsConnected className="size-3" /> stdio</span>
          <ConnStatus />
          <Button variant="ghost" size="sm" className="ml-auto" onClick={copy}>
            {copied ? <Check /> : <Copy />} {copied ? 'Copied' : 'Copy'}
          </Button>
        </header>
        <pre className="mcp-code"><code>{text}</code></pre>
        <p className="text-xs text-muted-foreground">
          Replace <code>&lt;path-to&gt;</code> with this repo's location. Add it to Claude Desktop, Claude Code or Cursor.
        </p>
      </section>
      <section className="mcp-card" aria-label="Tools">
        <header className="mcp-card-head"><h3 className="text-sm font-medium">{q.data.tools.length} tools</h3></header>
        <ul className="mcp-tools">
          {q.data.tools.map((t) => (
            <li key={t}>
              <code>{t}</code>
              {BLURB[t] && <span className="text-xs text-muted-foreground">{BLURB[t]}</span>}
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
