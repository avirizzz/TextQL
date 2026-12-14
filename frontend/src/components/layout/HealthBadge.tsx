import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

/** GET /api/health: shows LLM state; "manual mode" when the LLM is unavailable. */
export function HealthBadge() {
  const { data, isError } = useQuery({ queryKey: ['health'], queryFn: api.health, refetchInterval: 30_000 })
  const down = isError || data?.ok === false
  const status = down ? 'error' : data?.llm ? 'ok' : 'warn'
  const label = down ? 'API offline' : data?.llm ? 'LLM on' : 'manual mode'
  const hint = down
    ? 'Cannot reach the backend'
    : data?.llm
      ? 'Agent is online'
      : 'No LLM key configured: SQL editor, schema and terminal still work'
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span className="mono flex items-center gap-1.5 text-[11px] text-muted-foreground" role="status">
          <span className="status-dot" data-status={status} data-pulse={!down && !!data?.llm} />
          {label}
        </span>
      </TooltipTrigger>
      <TooltipContent>{hint}</TooltipContent>
    </Tooltip>
  )
}
