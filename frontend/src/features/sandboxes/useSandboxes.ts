import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { errorMessage } from '@/lib/http'
import type { SandboxInfo } from '@/lib/types'
import { useWorkspaceStore } from '@/stores/workspace'

export const KEYS = { list: ['sandboxes'], templates: ['sandbox-templates'] } as const

export function useSandboxQueries() {
  const templates = useQuery({ queryKey: KEYS.templates, queryFn: api.sandboxTemplates, staleTime: 300_000 })
  const sandboxes = useQuery({ queryKey: KEYS.list, queryFn: api.sandboxes })
  return { templates, sandboxes }
}

/** All sandbox mutations: invalidate the list, refresh the datasource switcher, toast the outcome. */
export function useSandboxMutations() {
  const qc = useQueryClient()
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: KEYS.list })
    void useWorkspaceStore.getState().loadDatasources().catch(() => undefined)
  }
  const onError = (e: unknown) => toast.error(errorMessage(e))
  const created = (sb: SandboxInfo) => {
    toast.success(`Sandbox "${sb.name}" is ready`)
    refresh()
  }

  return {
    create: useMutation({
      mutationFn: (v: { name: string; template: string }) => api.createSandbox(v.name, v.template),
      onSuccess: created, onError,
    }),
    clone: useMutation({
      mutationFn: (v: { name: string; source: string }) => api.cloneSandbox(v.name, v.source),
      onSuccess: created, onError,
    }),
    importFile: useMutation({
      mutationFn: (v: { file: File; name: string }) => api.importSandbox(v.file, v.name),
      onSuccess: created, onError,
    }),
    snapshot: useMutation({
      mutationFn: (v: { id: string; label: string }) => api.snapshotSandbox(v.id, v.label),
      onSuccess: () => {
        toast.success('Snapshot saved')
        refresh()
      },
      onError,
    }),
    restore: useMutation({
      mutationFn: (v: { id: string; snapshot: string }) => api.restoreSandbox(v.id, v.snapshot),
      onSuccess: (_d, v) => {
        toast.success('Sandbox restored from snapshot')
        void useWorkspaceStore.getState().loadSchema(v.id, true)
        refresh()
      },
      onError,
    }),
    remove: useMutation({
      mutationFn: (id: string) => api.deleteSandbox(id),
      onSuccess: () => {
        toast.success('Sandbox deleted')
        refresh()
      },
      onError,
    }),
  }
}

export type SandboxMutations = ReturnType<typeof useSandboxMutations>
