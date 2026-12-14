// Small formatting helpers shared by chat + trace views.
export function fmtMs(ms?: number | null): string {
  if (ms == null) return '–'
  if (ms < 1000) return `${Math.round(ms)}ms`
  return `${(ms / 1000).toFixed(ms < 10_000 ? 2 : 1)}s`
}

export function fmtCost(usd?: number | null): string {
  if (usd == null) return '–'
  if (usd === 0) return '$0'
  return usd < 0.01 ? `$${usd.toFixed(4)}` : `$${usd.toFixed(3)}`
}

export function fmtNum(n?: number | null): string {
  return n == null ? '–' : n.toLocaleString()
}

export function fmtClock(ms: number): string {
  const d = new Date(ms)
  const p = (n: number, w = 2) => String(n).padStart(w, '0')
  return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}.${p(d.getMilliseconds(), 3)}`
}

const LABELS: Record<string, string> = {
  understand: 'Understanding the question',
  classify: 'Classifying intent',
  intent: 'Classifying intent',
  retrieve: 'Finding relevant tables',
  retrieval: 'Finding relevant tables',
  plan: 'Planning the query',
  generate: 'Writing SQL',
  generate_sql: 'Writing SQL',
  validate: 'Validating SQL',
  validate_sql: 'Validating SQL',
  execute: 'Running the query',
  execute_sql: 'Running the query',
  repair: 'Self-correcting',
  correct: 'Self-correcting',
  chart: 'Choosing a chart',
  answer: 'Composing the answer',
  respond: 'Composing the answer',
  approve: 'Waiting for approval',
  clarify: 'Asking for clarification',
  shell: 'Running shell command',
}

export function nodeLabel(node: string, label?: string): string {
  if (label) return label
  const known = LABELS[node.toLowerCase()]
  if (known) return known
  const t = node.replace(/[_-]+/g, ' ').trim()
  return t.charAt(0).toUpperCase() + t.slice(1)
}

/** Confidence is 0..1 (or 0..100); returns 0..100. */
export function pct(c?: number | null): number {
  if (c == null || Number.isNaN(c)) return 0
  return Math.round(Math.max(0, Math.min(100, c <= 1 ? c * 100 : c)))
}
