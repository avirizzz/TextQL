// Shapes returned by /api/traces (see backend/app/agent/trace_recorder.py).
export interface TraceSummary {
  run_id: string
  question: string
  status: string
  duration_ms: number
  started_at: string
  datasource_id: string
  user: string
  steps: number
}
export interface Step {
  t: number
  kind: 'node_start' | 'node_end' | 'llm_start' | 'llm_end' | 'llm_error' | 'tool_start' | 'tool_end' | 'event'
  component: string
  label: string
  detail: Record<string, unknown>
}
export interface Trace extends Omit<TraceSummary, 'steps'> {
  thread_id: string
  steps: Step[]
}

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path, { credentials: 'include' })
  if (!r.ok) throw new Error(r.status === 401 || r.status === 403 ? 'auth' : `HTTP ${r.status}`)
  return r.json() as Promise<T>
}
export const listTraces = () => get<TraceSummary[]>('/api/traces?limit=40')
export const getTrace = (id: string) => get<Trace>(`/api/traces/${encodeURIComponent(id)}`)
