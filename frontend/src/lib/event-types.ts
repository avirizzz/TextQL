// Agent SSE event payloads. CANONICAL contract: the backend must emit exactly these shapes.
import type { ChartSpec, PlanResult, QueryResult, ValidationResult } from './types'

export type InterruptKind = 'clarify' | 'approve_query' | 'approve_write'
export type EventType =
  | 'run_started' | 'node' | 'plan' | 'token' | 'tables' | 'schema' | 'sql' | 'validation' | 'result'
  | 'chart' | 'shell' | 'interrupt' | 'answer' | 'usage' | 'error' | 'done'

export type SchemaOp =
  | 'add_table' | 'drop_table' | 'rename_table' | 'add_column' | 'drop_column' | 'rename_column'
  | 'add_index' | 'add_view' | 'drop_view' | 'data'
export interface ChangeColumn { name: string; type?: string; primary_key?: boolean; ref?: string }
export interface SchemaChange {
  op: SchemaOp
  table: string
  column?: string
  new_name?: string
  type?: string
  columns?: ChangeColumn[]
  destructive?: boolean
  summary: string
}
/** Agent pointing at the diagram: `focus` = where the data lives, `preview` = what a statement would change. */
export interface SchemaData {
  mode: 'focus' | 'preview' | 'applied'
  tables: string[]
  columns?: Record<string, string[]>
  reasons?: Record<string, string>
  changes?: SchemaChange[]
  note?: string
  /** A brand-new database designed from requirements: draw only the proposed tables. */
  project?: boolean
}

export interface RunStartedData { run_id: string; thread_id?: string; datasource_id?: string }
export interface NodeData { node: string; status: 'start' | 'end'; label?: string; ms?: number }
export interface PlanData { steps: string[]; intent?: string; subtasks?: { id: string; question: string }[] }
export interface TokenData { text: string; node?: string }
export interface TablesData {
  tables: string[]
  columns?: Record<string, string[]>
  scores?: Record<string, number>
  reasons?: Record<string, string>
}
export interface SqlData {
  sql: string
  attempt?: number
  dialect?: string
  plan?: string[]
  assumptions?: string[]
  confidence?: number
  explanation?: string
}
export type ValidationData = Partial<ValidationResult> & { ok: boolean; attempt?: number }
export type ResultData = QueryResult & { sql?: string }
export type ChartData = Partial<ChartSpec> & { spec?: ChartSpec }
export interface ShellData { command: string; output?: string; ok?: boolean }
export interface InterruptOption { label: string; value: string }
export interface InterruptData {
  kind: InterruptKind
  question?: string // clarify
  options?: InterruptOption[] | string[] // clarify
  sql?: string // approve_query / approve_write
  statements?: string[]
  plan?: PlanResult
  validation?: ValidationResult
  destructive?: boolean
  approval_token?: string
  action_id?: string
  channel?: "database" | "terminal"
  requires_passkey?: boolean
  message?: string
  reason?: string
  datasource_id?: string
  changes?: SchemaChange[]
}
export interface SourceRef { kind: 'table' | 'write' | 'database' | 'document' | 'glossary' | 'example' | 'web' | 'memory'; label: string; detail?: string }
export interface AnswerData {
  text: string
  confidence?: number
  caveats?: string[]
  followups?: string[]
  sources?: SourceRef[]
  sql?: string
  run_id?: string
  /** A database the agent just created: switch the workspace to it. */
  open_datasource?: string
}
export interface ModelCall { model: string; purpose: string; tokens_in: number; tokens_out: number; ms: number }
export interface UsageData {
  tokens_in?: number
  tokens_out?: number
  cost_usd?: number
  latency_ms?: number
  retries?: number
  model_calls?: ModelCall[]
}
export interface ErrorData { message: string; code?: string; recoverable?: boolean; suggestions?: string[]; tables?: string[] }
export interface DoneData { run_id?: string; status?: 'completed' | 'interrupted' | 'failed' | 'cancelled' }

export interface EventDataMap {
  run_started: RunStartedData
  node: NodeData
  plan: PlanData
  token: TokenData
  tables: TablesData
  schema: SchemaData
  sql: SqlData
  validation: ValidationData
  result: ResultData
  chart: ChartData
  shell: ShellData
  interrupt: InterruptData
  answer: AnswerData
  usage: UsageData
  error: ErrorData
  done: DoneData
}
export type AgentEvent = { [K in EventType]: { type: K; data: EventDataMap[K] } }[EventType]

export type ResumePayload =
  | { answer: string } // clarify
  | { approved: boolean; sql?: string; passkey?: string } // approve_query / approve_write

