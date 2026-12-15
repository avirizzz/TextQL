import { useEffect, useState } from 'react'
import { useMcpActivity } from './useMcp'

const LIVE_S = 120

// Audit ts may lack a zone; treat it as UTC.
const toMs = (ts: string) => Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(ts) ? ts : `${ts}Z`)

function ago(s: number) {
  if (s < 60) return `${s}s ago`
  if (s < 3600) return `${Math.floor(s / 60)}m ago`
  return s < 86400 ? `${Math.floor(s / 3600)}h ago` : `${Math.floor(s / 86400)}d ago`
}

/** Live badge from the newest MCP audit entry (stdio has no session to ping). */
export function ConnStatus() {
  const { data } = useMcpActivity()
  const last = data?.[0]
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 5000)
    return () => clearInterval(t)
  }, [])
  if (!last) return <span className="chip" title="No MCP call recorded yet">no client yet</span>
  const secs = Math.max(0, Math.round((now - toMs(last.ts)) / 1000))
  const live = secs < LIVE_S
  return (
    <span className="chip gap-1.5" data-tone={live ? 'ok' : 'warn'} title={`Last call: ${last.action}`}>
      <span className="mcp-dot" data-live={live} /> {live ? 'client active' : 'idle'} · {ago(secs)}
    </span>
  )
}
