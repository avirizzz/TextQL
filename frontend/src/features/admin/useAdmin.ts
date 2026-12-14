import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import { useWorkspaceStore } from '@/stores/workspace'

export function useUsers() {
  return useQuery({ queryKey: ['users'], queryFn: api.listUsers })
}

/** Table names of the primary datasource, for the allowed-tables picker. */
export function usePrimaryTables() {
  const primary = useWorkspaceStore((s) => s.datasources.find((d) => d.kind === 'primary'))
  const q = useQuery({
    queryKey: ['schema', primary?.id],
    queryFn: () => api.schema(primary!.id),
    enabled: !!primary,
    staleTime: 300_000,
  })
  return { tables: q.data?.tables.map((t) => t.name).sort() ?? [], loading: q.isLoading }
}

export function useUserMutations() {
  const qc = useQueryClient()
  const onError = (e: unknown) => toast.error(errorMessage(e))
  const done = (msg: string) => () => {
    toast.success(msg)
    void qc.invalidateQueries({ queryKey: ['users'] })
  }
  return {
    create: useMutation({ mutationFn: api.createUser, onSuccess: done('User created'), onError }),
    update: useMutation({
      mutationFn: (v: { id: number; patch: Parameters<typeof api.updateUser>[1] }) => api.updateUser(v.id, v.patch),
      onSuccess: done('User updated'),
      onError,
    }),
  }
}

export type UserMutations = ReturnType<typeof useUserMutations>
