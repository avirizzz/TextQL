import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'

export const REFRESH_MS = 15_000
export const WINDOWS = [
  { value: '1h', hours: 1, label: '1 h' },
  { value: '24h', hours: 24, label: '24 h' },
  { value: '7d', hours: 168, label: '7 d' },
] as const
export type WindowValue = (typeof WINDOWS)[number]['value']

export function useMetrics(hours: number) {
  return useQuery({
    queryKey: ['metrics', hours],
    queryFn: () => api.metrics(hours),
    refetchInterval: REFRESH_MS,
  })
}

export function useRuns() {
  return useQuery({ queryKey: ['runs'], queryFn: () => api.runs(50), refetchInterval: REFRESH_MS })
}

export function useAudit(action: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ['audit', action ?? 'all'],
    queryFn: () => api.audit(200, action ?? undefined),
    refetchInterval: REFRESH_MS,
    enabled,
  })
}

export function useAuditVerify(enabled: boolean) {
  return useQuery({ queryKey: ['audit-verify'], queryFn: api.auditVerify, refetchInterval: REFRESH_MS, enabled })
}
