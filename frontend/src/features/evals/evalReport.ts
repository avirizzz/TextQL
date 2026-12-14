// The eval report shape is owned by the backend harness; read it defensively with key aliases.
type Obj = Record<string, unknown>
const isObj = (v: unknown): v is Obj => !!v && typeof v === 'object' && !Array.isArray(v)

export interface EvalQuestion {
  id: string
  question: string
  gold_sql: string
  generated_sql: string | null
  difficulty: string
  tags: string[]
  passed: boolean
  error: string | null
}
export interface DifficultyRow { name: string; passed: number; total: number; accuracy: number }
export interface EvalMetrics {
  accuracy: number | null
  tableRecall: number | null
  hallucination: number | null
  retries: number | null
  p50: number | null
  p95: number | null
  cost: number | null
}
export interface EvalView {
  generatedAt: string | null
  total: number
  passed: number
  metrics: EvalMetrics
  difficulty: DifficultyRow[]
  questions: EvalQuestion[]
}

const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const str = (v: unknown): string | null => (typeof v === 'string' && v ? v : null)
const pct = (n: number | null) => (n == null ? null : n <= 1 ? n * 100 : n)

function pick(sources: Obj[], keys: string[]): number | null {
  for (const s of sources) for (const k of keys) if (num(s[k]) != null) return num(s[k])
  return null
}
function pickStr(o: Obj, keys: string[]): string | null {
  for (const k of keys) if (str(o[k])) return str(o[k])
  return null
}

function question(raw: unknown, i: number): EvalQuestion | null {
  if (!isObj(raw)) return null
  const flag = ['passed', 'correct', 'success', 'ok', 'match', 'execution_match', 'exec_match']
    .map((k) => raw[k]).find((v) => typeof v === 'boolean')
  const err = raw.error
  return {
    id: String(raw.id ?? i + 1),
    question: pickStr(raw, ['question', 'prompt']) ?? '',
    gold_sql: pickStr(raw, ['gold_sql', 'gold']) ?? '',
    generated_sql: pickStr(raw, ['generated_sql', 'predicted_sql', 'pred_sql', 'sql', 'generated']),
    difficulty: pickStr(raw, ['difficulty']) ?? 'unknown',
    tags: Array.isArray(raw.tags) ? raw.tags.filter((t): t is string => typeof t === 'string') : [],
    passed: flag === true,
    error: typeof err === 'string' && err ? err : null,
  }
}

function difficultyRows(sources: Obj[], qs: EvalQuestion[]): DifficultyRow[] {
  for (const s of sources) {
    const raw = s.by_difficulty ?? s.difficulty_breakdown ?? (isObj(s.difficulty) ? s.difficulty : null)
    if (!isObj(raw)) continue
    const rows = Object.entries(raw).flatMap(([name, v]): DifficultyRow[] => {
      if (num(v) != null) return [{ name, passed: 0, total: 0, accuracy: pct(num(v)) ?? 0 }]
      if (!isObj(v)) return []
      const total = num(v.total) ?? num(v.n) ?? num(v.count) ?? 0
      const passed = num(v.passed) ?? num(v.correct) ?? 0
      const acc = pct(num(v.accuracy) ?? num(v.execution_accuracy)) ?? (total ? (passed / total) * 100 : 0)
      return [{ name, passed, total, accuracy: acc }]
    })
    if (rows.length) return rows
  }
  const groups = new Map<string, EvalQuestion[]>()
  for (const q of qs) groups.set(q.difficulty, [...(groups.get(q.difficulty) ?? []), q])
  return [...groups].map(([name, g]) => {
    const passed = g.filter((q) => q.passed).length
    return { name, passed, total: g.length, accuracy: (passed / g.length) * 100 }
  })
}

export function normalizeReport(raw: unknown): EvalView | null {
  if (!isObj(raw) || !Object.keys(raw).length) return null
  const sources = [raw, ...['summary', 'metrics', 'aggregate', 'totals'].map((k) => raw[k]).filter(isObj)]
  const list = ['results', 'questions', 'items', 'per_question', 'rows', 'details'].map((k) => raw[k]).find(Array.isArray)
  const questions = (list ?? []).map(question).filter((q): q is EvalQuestion => q !== null)
  const total = pick(sources, ['total', 'n', 'count', 'num_questions']) ?? questions.length
  const passedN = questions.filter((q) => q.passed).length
  const cost = pick(sources, ['cost_per_question', 'cost_per_question_usd', 'avg_cost_usd'])
  const totalCost = pick(sources, ['cost_usd', 'total_cost_usd', 'cost'])
  const halluc = pick(sources, ['hallucination_rate', 'hallucinations_rate'])
  return {
    generatedAt: pickStr(raw, ['generated_at', 'timestamp', 'finished_at', 'ts']),
    total,
    passed: questions.length ? passedN : Math.round(((pct(pick(sources, ['execution_accuracy', 'accuracy'])) ?? 0) / 100) * total),
    metrics: {
      accuracy: pct(pick(sources, ['execution_accuracy', 'exec_accuracy', 'accuracy'])) ?? (questions.length ? (passedN / questions.length) * 100 : null),
      tableRecall: pct(pick(sources, ['table_recall', 'schema_recall', 'recall'])),
      hallucination: pct(halluc),
      retries: pick(sources, ['avg_retries', 'mean_retries', 'retries_avg', 'retries']),
      p50: pick(sources, ['p50_latency_ms', 'latency_p50_ms', 'p50_ms', 'p50']),
      p95: pick(sources, ['p95_latency_ms', 'latency_p95_ms', 'p95_ms', 'p95']),
      cost: cost ?? (totalCost != null && total ? totalCost / total : null),
    },
    difficulty: difficultyRows(sources, questions),
    questions,
  }
}

/** Changes whenever a new report is written; used to detect run completion. */
export function reportSignature(raw: unknown): string {
  return isObj(raw) ? `${pickStr(raw, ['generated_at', 'timestamp', 'finished_at', 'ts'])}:${JSON.stringify(raw).length}` : 'none'
}
