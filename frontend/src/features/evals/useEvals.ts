import { useEffect, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/lib/api'
import { ApiError, errorMessage } from '@/lib/http'
import { normalizeReport, reportSignature } from './evalReport'

const POLL_MS = 3000
const MAX_RUN_MS = 10 * 60_000

/** Latest report plus a run trigger that polls until a newer report appears. */
export function useEvals() {
  // baseline signature while a run is in flight; null when idle
  const [baseline, setBaseline] = useState<string | null>(null)
  const query = useQuery({
    queryKey: ['evals-latest'],
    queryFn: async () => {
      try {
        return await api.evalsLatest()
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return null
        throw e
      }
    },
    retry: 1,
    refetchInterval: (q) => (baseline !== null && reportSignature(q.state.data) === baseline ? POLL_MS : false),
  })

  const signature = query.data === undefined ? null : reportSignature(query.data)
  const running = baseline !== null && (signature === null || signature === baseline)

  useEffect(() => {
    if (baseline === null || signature === null) return
    if (signature !== baseline) return void toast.success('Eval run finished')
    const t = window.setTimeout(() => setBaseline(null), MAX_RUN_MS)
    return () => window.clearTimeout(t)
  }, [baseline, signature])

  const start = useMutation({
    mutationFn: api.runEvals,
    onSuccess: () => {
      toast.info('Eval run started. This can take a few minutes.')
      setBaseline(signature ?? 'none')
    },
    onError: (e) => toast.error(errorMessage(e)),
  })

  return { query, report: normalizeReport(query.data), running: running || start.isPending, start: () => start.mutate() }
}
