// One typed function per endpoint in CONTRACTS §8. Thread streaming lives in sse.ts.
import { ApiError, request } from './http'
import type {
  AdminUser, ApprovalRequired, AttachmentRef, AuditEvent, AuditVerify, Checkpoint, McpActivity, McpInfo, McpProposal, McpToken, McpTokenCreated, Datasource, EvalReport,
  ExplainResponse, FixResponse, Health, MeResponse, MemoryFact, MetricsSummary, PlanResult, QueryResult, Role, Run,
  SandboxInfo, SchemaResponse, SnapshotInfo, SqlRunResponse, TemplateInfo, Thread, ThreadDetail, TranspileResult,
  User, UserPrefs, ValidationResult, Dialect,
} from './types'

const json = <T>(path: string, body?: unknown, method = 'POST') => request<T>(path, { method, body: body ?? {} })

export const api = {
  health: () => request<Health>('/health', { quiet401: true }),

  // auth
  login: (username: string, password: string) =>
    request<{ user: User }>('/auth/login', { body: { username, password }, quiet401: true }),
  logout: () => request<void>('/auth/logout', { method: 'POST', quiet401: true }),
  me: () => request<MeResponse>('/auth/me', { quiet401: true }),

  // users (admin)
  listUsers: () => request<AdminUser[]>('/users'),
  createUser: (b: { username: string; password: string; role: Role; allowed_tables?: string[] | null }) =>
    json<AdminUser>('/users', b),
  updateUser: (id: number, b: Partial<{ role: Role; disabled: boolean; password: string; allowed_tables: string[] | null }>) =>
    json<AdminUser>(`/users/${id}`, b, 'PATCH'),

  workforceAccess: (id: string) => request<{ unlocked: boolean; agent_id: string | null; employee_code: string | null }>(
    `/workspaces/${encodeURIComponent(id)}/access`,
  ),
  employeePasskey: (id: string, employee_code: string) => json<{ passkey: string }>(
    `/workspaces/${encodeURIComponent(id)}/employee-passkey`, { employee_code },
  ),
  unlockWorkforce: (id: string, passkey: string) => json<{ unlocked: boolean; agent_id: string; employee_code: string }>(
    `/workspaces/${encodeURIComponent(id)}/unlock`, { passkey },
  ),
  actionPasskey: (id: string) => json<{ passkey: string; expires_in: number }>(
    `/workspace-actions/${encodeURIComponent(id)}/passkey`,
  ),

  // datasources
  datasources: () => request<Datasource[]>('/datasources'),
  schema: (id: string) => request<SchemaResponse>(`/datasources/${encodeURIComponent(id)}/schema`),
  sample: (id: string, table: string) =>
    request<QueryResult>(`/datasources/${encodeURIComponent(id)}/tables/${encodeURIComponent(table)}/sample`),

  // sandboxes
  sandboxTemplates: () => request<TemplateInfo[]>('/sandboxes/templates'),
  sandboxes: () => request<SandboxInfo[]>('/sandboxes'),
  createSandbox: (name: string, template: string) => json<SandboxInfo>('/sandboxes', { name, template }),
  importSandbox: (file: File, name: string) => {
    const form = new FormData()
    form.append('file', file)
    form.append('name', name)
    return request<SandboxInfo>('/sandboxes/import', { form })
  },
  cloneSandbox: (name: string, source_id: string) => json<SandboxInfo>('/sandboxes/clone', { name, source_id }),
  deleteSandbox: (id: string) => request<void>(`/sandboxes/${id}`, { method: 'DELETE' }),
  snapshotSandbox: (id: string, label = '') => json<SnapshotInfo>(`/sandboxes/${id}/snapshots`, { label }),
  restoreSandbox: (id: string, snapshot_id: string) => json<void>(`/sandboxes/${id}/restore`, { snapshot_id }),
  exportSandbox: (id: string) => request<string>(`/sandboxes/${id}/export`),
  exportSandboxUrl: (id: string) => `/api/sandboxes/${id}/export`,

  // threads
  threads: () => request<Thread[]>('/threads'),
  createThread: (datasource_id: string, title?: string) => json<Thread>('/threads', { datasource_id, title }),
  thread: (id: string) => request<ThreadDetail>(`/threads/${id}`),
  renameThread: (id: string, title: string) => json<Thread>(`/threads/${id}`, { title }, 'PATCH'),
  deleteThread: (id: string) => request<void>(`/threads/${id}`, { method: 'DELETE' }),
  checkpoints: (id: string) => request<Checkpoint[]>(`/threads/${id}/checkpoints`),
  cancelThread: (id: string) => json<{ cancelled: boolean }>(`/threads/${id}/cancel`),
  upload: (file: File) => uploadFile('/uploads', file),
  createWorkspace: (name: string) => json<SandboxInfo>('/workspaces', { name }),
  importUpload: (id: string, sandbox_id: string, table: string) =>
    json<{ rows: number }>(`/uploads/${id}/import`, { sandbox_id, table }),

  // sql
  runSql: (datasource_id: string, sql: string, approval_token?: string) =>
    runSql({ datasource_id, sql, approval_token }),
  validateSql: (datasource_id: string, sql: string) => json<ValidationResult>('/sql/validate', { datasource_id, sql }),
  planSql: (datasource_id: string, sql: string) => json<PlanResult>('/sql/plan', { datasource_id, sql }),
  fixSql: (datasource_id: string, sql: string, error: string) => json<FixResponse>('/sql/fix', { datasource_id, sql, error }),
  explainSql: (datasource_id: string, sql: string) => json<ExplainResponse>('/sql/explain', { datasource_id, sql }),
  transpile: (sql: string, source: Dialect, target: Dialect, test = false) =>
    json<TranspileResult>('/sql/transpile', { sql, source, target, test }),

  // runs / feedback / metrics
  runs: (limit = 50) => request<Run[]>('/runs', { query: { limit } }),
  feedback: (run_id: string, rating: 'up' | 'down', comment?: string) =>
    json<void>(`/runs/${run_id}/feedback`, { rating, comment }),
  metrics: (hours = 24) => request<MetricsSummary>('/metrics/summary', { query: { hours } }),

  // me
  prefs: () => request<UserPrefs>('/me/preferences'),
  savePrefs: (p: UserPrefs) => json<UserPrefs>('/me/preferences', p, 'PUT'),
  memory: () => request<MemoryFact[]>('/me/memory'),
  forget: (key: string) => request<void>(`/me/memory/${encodeURIComponent(key)}`, { method: 'DELETE' }),

  // admin / evals
  audit: (limit = 100, action?: string) => request<AuditEvent[]>('/audit', { query: { limit, action } }),
  auditVerify: () => request<AuditVerify>('/audit/verify'),

  // mcp
  mcpInfo: () => request<McpInfo>('/mcp/info'),
  mcpActivity: () => request<McpActivity[]>('/mcp/activity', { query: { limit: 30 } }),
  mcpProposals: () => request<McpProposal[]>('/mcp/proposals'),
  mcpApprove: (id: string) => request<McpProposal>(`/mcp/proposals/${id}/approve`, { method: 'POST' }),
  mcpTokens: () => request<McpToken[]>('/mcp/tokens'),
  mcpTokenCreate: (name: string, days: number) => json<McpTokenCreated>('/mcp/tokens', { name, days }),
  mcpTokenRevoke: (id: string) => request<McpToken>(`/mcp/tokens/${id}/revoke`, { method: 'POST' }),
  mcpReject: (id: string) => request<McpProposal>(`/mcp/proposals/${id}/reject`, { method: 'POST' }),
  evalsLatest: () => request<EvalReport>('/evals/latest'),
  runEvals: () => json<{ started: boolean }>('/evals/run'),
}

function uploadFile(path: string, file: File) {
  const form = new FormData()
  form.append('file', file)
  return request<AttachmentRef>(path, { form })
}

/** Sandbox writes answer 409 with an approval token; surface it as a value instead of an error. */
async function runSql(b: { datasource_id: string; sql: string; approval_token?: string }) {
  try {
    return { kind: 'ok' as const, data: await request<SqlRunResponse>('/sql/run', { body: b }) }
  } catch (e) {
    if (e instanceof ApiError && e.status === 409) {
      const d = e.detail as Partial<ApprovalRequired> | null
      if (d && d.needs_approval) return { kind: 'approval' as const, data: d as ApprovalRequired }
    }
    throw e
  }
}
