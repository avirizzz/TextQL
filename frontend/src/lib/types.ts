// Mirrors backend models: app/core/types.py, app/db/models.py, app/agent/events.py, CONTRACTS §3-§8.

export type Role = 'admin' | 'analyst' | 'viewer'
export type Permission = 'ask' | 'read' | 'sandbox' | 'write' | 'upload' | 'terminal' | 'users' | 'audit' | 'evals'
export type DatasourceKind = 'primary' | 'sandbox' | 'external'
export type Dialect = 'sqlite' | 'postgres' | 'mysql'
export type JsonValue = string | number | boolean | null | JsonValue[] | { [k: string]: JsonValue }
export type Cell = string | number | boolean | null

export interface UserCtx {
  id: number
  username: string
  role: Role
  allowed_tables: string[] | null
}
export type User = UserCtx
export interface MeResponse {
  user: User
  permissions: Permission[]
}

export interface Datasource {
  id: string
  name: string
  kind: DatasourceKind
  dialect: Dialect
  readonly: boolean
  owner: string | null
  description: string
  workspace_profile?: "workforce" | "client_ops" | null
}

export interface AttachmentRef {
  id: string
  kind: 'image' | 'audio' | 'document' | 'csv'
  name: string
}

// ---- schema / sql ----
export interface ColumnInfo {
  name: string
  type: string
  nullable: boolean
  primary_key: boolean
  description: string
  pii: boolean
}
export interface ForeignKey {
  column: string
  ref_table: string
  ref_column: string
}
export interface TableSchema {
  name: string
  columns: ColumnInfo[]
  foreign_keys: ForeignKey[]
  row_count: number | null
  description: string
}
export interface SchemaResponse {
  tables: TableSchema[]
  fingerprint: string
}
export interface ValidationResult {
  ok: boolean
  errors: string[]
  warnings: string[]
  normalized_sql: string | null
  statement_kind: 'read' | 'write'
  destructive: boolean
  tables: string[]
  columns: string[]
}
export interface PlanResult {
  steps: string[]
  full_scans: string[]
  est_rows_scanned: number
  requires_approval: boolean
}
export interface QueryResult {
  columns: string[]
  rows: Cell[][]
  row_count: number
  truncated: boolean
  elapsed_ms: number
}
export interface WriteResult {
  statements: number
  rows_affected: number
  elapsed_ms: number
  messages: string[]
}
export interface TranspileResult {
  ok: boolean
  sql: string | null
  source_dialect: string
  target_dialect: string
  errors: string[]
  warnings: string[]
  tested_on_target: boolean
  target_message: string | null
}
export type ChartType = 'bar' | 'line' | 'area' | 'pie' | 'scatter' | 'kpi' | 'table'
export interface ChartSpec {
  type: ChartType
  x: string | null
  y: string[]
  series: string | null
  title: string
}
/** POST /sql/run: either a result, a write, or (HTTP 409) an approval request. */
export type SqlRunResponse = { result: QueryResult } | { write: WriteResult }
export interface ApprovalRequired {
  needs_approval: true
  approval_token: string
  validation: ValidationResult
  statements: string[]
}
export interface FixResponse {
  sql: string
  explanation: string
}
export interface ExplainResponse {
  explanation: string
  steps: string[]
}

import type { InterruptData } from './event-types'
export * from './event-types'

// ---- threads / runs ----
export interface Thread {
  id: string
  user_id?: number
  title: string
  datasource_id: string
  created_at: string
  updated_at: string
}
export interface ChatMessage {
  role: 'user' | 'assistant' | 'system' | 'tool'
  content: string
  meta?: Record<string, JsonValue> | null
}
export interface ThreadDetail {
  thread: Thread
  messages: ChatMessage[]
  interrupt: InterruptData | null
}
export interface Checkpoint { id: string; ts: string; node: string; step: number }
export type RunStatus = 'running' | 'success' | 'error' | 'cancelled' | string
export interface Run {
  id: string
  thread_id: string
  user_id: number
  datasource_id: string
  question: string
  status: RunStatus
  sql: string | null
  error: string | null
  intent: string | null
  tokens_in: number
  tokens_out: number
  cost_usd: number
  latency_ms: number
  retries: number
  models: Record<string, JsonValue> | null
  created_at: string
}

// ---- sandboxes ----
export interface TemplateInfo { id: string; name: string; description: string; icon: string }
export interface SnapshotInfo { id: string; label: string; created_at: string; size_bytes: number }
export interface SandboxInfo {
  id: string
  name: string
  template: string
  owner: string
  created_at: string
  size_bytes: number
  tables: number
  snapshots: SnapshotInfo[]
}

// ---- prefs / memory / ops ----
export interface UserPrefs {
  verbosity: 'brief' | 'normal' | 'detailed'
  chart_preference: 'auto' | 'bar' | 'line' | 'pie' | 'table'
  default_datasource: string | null
  dialect: Dialect
  show_trace: boolean
  custom_instructions: string // <= 500 chars
}
export const DEFAULT_PREFS: UserPrefs = {
  verbosity: 'normal',
  chart_preference: 'auto',
  default_datasource: null,
  dialect: 'sqlite',
  show_trace: true,
  custom_instructions: '',
}
export interface MemoryFact { key: string; text: string; [k: string]: JsonValue }
export interface MetricsSummary {
  runs: number
  success_rate: number
  p50_ms: number
  p95_ms: number
  tokens_in: number
  tokens_out: number
  cost_usd: number
  by_status: Record<string, number>
  by_intent: Record<string, number>
  by_model: Record<string, number>
  timeline: { bucket: string; runs: number; errors: number; p95_ms: number }[]
}
export interface AuditEvent {
  id: number
  ts: string
  user_id: number | null
  username: string
  action: string
  target: string
  detail: Record<string, JsonValue> | null
  ip: string | null
  prev_hash: string
  hash: string
}
export interface AuditVerify { ok: boolean; broken_id: number | null }
export interface Health { ok: boolean; llm: boolean; datasources: number | string[]; index: boolean | string; enterprise?: boolean }
export interface AdminUser extends User { disabled: boolean; created_at: string }
export interface EvalReport { [k: string]: JsonValue }

export interface McpInfo {
  tools: string[]; server: string; config: Record<string, unknown>; python: string
  http: { command: string; url: string; public_host: string | null }
}
export interface McpToken {
  id: string; name: string; prefix: string; status: 'active' | 'expired' | 'revoked'; created_by: string
  created_at: string; expires_at: string; last_used_at: string | null
}
export interface McpTokenCreated extends McpToken { token: string }
export interface McpActivity {
  id: number; ts: string; user: string; action: string; target: string; detail: Record<string, JsonValue> | null
}
export interface McpProposal {
  id: string; workspace_id: string; proposer: string; sql: string; reason: string; statements: string[]
  destructive: boolean; status: string; decided_by: string | null; result: string | null
  created_at: string; decided_at: string | null
}
