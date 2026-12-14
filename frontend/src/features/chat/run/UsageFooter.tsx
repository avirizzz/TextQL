// Tokens / cost / latency footer; hover reveals the per-call model breakdown.
import { ArrowsClockwise, Coins, Gauge, Timer } from '@phosphor-icons/react'
import { HoverCard, HoverCardContent, HoverCardTrigger } from '@/components/ui/hover-card'
import type { UsageData } from '@/lib/types'
import { fmtCost, fmtMs, fmtNum } from '../format'

export function UsageFooter({ u }: { u: UsageData }) {
  const calls = u.model_calls ?? []
  return (
    <HoverCard openDelay={150}>
      <HoverCardTrigger asChild>
        <div className="usage" tabIndex={0}>
          <span><Gauge className="size-3" /><b className="num">{fmtNum((u.tokens_in ?? 0) + (u.tokens_out ?? 0))}</b> tok</span>
          <span><Coins className="size-3" /><b className="num">{fmtCost(u.cost_usd)}</b></span>
          <span><Timer className="size-3" /><b className="num">{fmtMs(u.latency_ms)}</b></span>
          {!!u.retries && <span><ArrowsClockwise className="size-3" /><b className="num">{u.retries}</b> retr{u.retries > 1 ? 'ies' : 'y'}</span>}
          {calls.length > 0 && <span>{calls.length} model call{calls.length > 1 ? 's' : ''}</span>}
        </div>
      </HoverCardTrigger>
      <HoverCardContent className="usage-card" align="start">
        <div className="eyebrow">Model calls</div>
        {calls.length === 0 && <p className="text-xs text-muted-foreground">No per-call breakdown reported.</p>}
        {calls.map((c, i) => (
          <div key={i} className="usage-call">
            <span className="mono truncate">{c.model}</span>
            <span className="text-muted-foreground">{c.purpose}</span>
            <span className="num">{fmtNum(c.tokens_in)}→{fmtNum(c.tokens_out)}</span>
            <span className="num">{fmtMs(c.ms)}</span>
          </div>
        ))}
        <div className="usage-total num">
          in {fmtNum(u.tokens_in)} · out {fmtNum(u.tokens_out)} · {fmtCost(u.cost_usd)}
        </div>
      </HoverCardContent>
    </HoverCard>
  )
}
