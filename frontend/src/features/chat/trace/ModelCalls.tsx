// Model calls table + totals from the usage event.
import type { UsageData } from '@/lib/types'
import { fmtCost, fmtMs, fmtNum } from '../format'

export function ModelCalls({ usage }: { usage: UsageData | null }) {
  if (!usage) return <p className="trace-empty">Usage is reported when the run finishes.</p>
  const calls = usage.model_calls ?? []
  return (
    <div className="mc">
      <div className="mc-totals">
        <Stat k="Cost" v={fmtCost(usage.cost_usd)} />
        <Stat k="Tokens in" v={fmtNum(usage.tokens_in)} />
        <Stat k="Tokens out" v={fmtNum(usage.tokens_out)} />
        <Stat k="Latency" v={fmtMs(usage.latency_ms)} />
        <Stat k="Retries" v={fmtNum(usage.retries ?? 0)} />
      </div>
      {calls.length > 0 && (
        <div className="mc-wrap">
          <table className="mc-table">
            <thead>
              <tr><th>Model</th><th>Purpose</th><th>In</th><th>Out</th><th>Time</th></tr>
            </thead>
            <tbody>
              {calls.map((c, i) => (
                <tr key={i}>
                  <td className="mono">{c.model}</td>
                  <td>{c.purpose}</td>
                  <td className="num">{fmtNum(c.tokens_in)}</td>
                  <td className="num">{fmtNum(c.tokens_out)}</td>
                  <td className="num">{fmtMs(c.ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function Stat({ k, v }: { k: string; v: string }) {
  return (
    <div className="mc-stat">
      <span className="eyebrow">{k}</span>
      <b className="num accent-gradient-text">{v}</b>
    </div>
  )
}
