import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/lib/api'

const REFRESH_MS = 10_000

export const useMcpInfo = () => useQuery({ queryKey: ['mcp-info'], queryFn: api.mcpInfo })
export const useMcpActivity = () =>
  useQuery({ queryKey: ['mcp-activity'], queryFn: api.mcpActivity, refetchInterval: REFRESH_MS })
export const useMcpProposals = () =>
  useQuery({ queryKey: ['mcp-proposals'], queryFn: api.mcpProposals, refetchInterval: REFRESH_MS })

/** Approve or reject a proposal, then refresh the lists. */
export function useDecide() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, approve }: { id: string; approve: boolean }) =>
      approve ? api.mcpApprove(id) : api.mcpReject(id),
    onSuccess: (p) => toast.success(p.status === 'applied' ? 'Change applied' : `Proposal ${p.status}`),
    onError: (e: Error) => toast.error(e.message),
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: ['mcp-proposals'] })
      void qc.invalidateQueries({ queryKey: ['mcp-activity'] })
    },
  })
}

export const useMcpTokens = () => useQuery({ queryKey: ['mcp-tokens'], queryFn: api.mcpTokens })

export function useTokenActions(onCreated: (token: string) => void) {
  const qc = useQueryClient()
  const refresh = () => void qc.invalidateQueries({ queryKey: ['mcp-tokens'] })
  const create = useMutation({
    mutationFn: ({ name, days }: { name: string; days: number }) => api.mcpTokenCreate(name, days),
    onSuccess: (t) => onCreated(t.token),
    onError: (e: Error) => toast.error(e.message),
    onSettled: refresh,
  })
  const revoke = useMutation({
    mutationFn: api.mcpTokenRevoke,
    onSuccess: () => toast.success('Token revoked'),
    onError: (e: Error) => toast.error(e.message),
    onSettled: refresh,
  })
  return { create, revoke }
}
