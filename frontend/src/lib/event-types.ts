// Agent SSE events (app/agent/events.py, CONTRACTS §6). Re-exported from types.ts.
import type { ChartSpec, PlanResult, QueryResult, ValidationResult } from './types'

export type InterruptKind = 'clarify' | 'approve_query' | 'approve_write'
export type EventType =
  | 'run_started' | 'node' | 'plan' | 'token' | 'tables' | 'sql' | 'validation' | 'result'
  | 'chart' | 'shell' | 'interrupt' | 'answer' | 'usage' | 'error' | 'done'

export interface RunStartedData { run_id: string; thread_id?: string; datasource_id?: string }
export interface NodeData { node: string; status: 'start' | 'end'; label?: string; ms?: number }
export interface PlanData { steps: string[]; intent?: string }
export interface TokenData { text: string; node?: string }
export interface TablesData { tables: string[]; columns?: Record<string, string[]>; scores?: Record<string, number> }
export interface SqlData { sql: string; attempt?: number; explanation?: string }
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
  message?: string
}
export interface AnswerData { text: string; sql?: string; run_id?: string; suggestions?: string[] }
export interface UsageData { tokens_in?: number; tokens_out?: number; cost_usd?: number; latency_ms?: number; model?: string; retries?: number }
export interface ErrorData { message: string; code?: string; recoverable?: boolean; suggestions?: string[]; tables?: string[] }
export interface DoneData { run_id?: string; status?: string }

export interface EventDataMap {
  run_started: RunStartedData
  node: NodeData
  plan: PlanData
  token: TokenData
  tables: TablesData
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
  | { approved: boolean; sql?: string } // approve_query / approve_write

