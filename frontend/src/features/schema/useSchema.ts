// Schema fetched with react-query (cached per datasource) and mirrored into the workspace store
// so the SQL editor's completion provider sees the same data.
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { useWorkspaceStore } from '@/stores/workspace'

export function useSchema(dsId: string | null) {
  return useQuery({
    queryKey: ['schema', dsId],
    enabled: !!dsId,
    staleTime: 60_000,
    queryFn: async () => {
      const schema = await api.schema(dsId!)
      useWorkspaceStore.setState((s) => ({ schemaByDs: { ...s.schemaByDs, [dsId!]: schema } }))
      return schema
    },
  })
}
