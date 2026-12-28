# TextQL contracts

Every module is built in parallel against this file. Do not change a signature here without the integrator.
Already written (import, don't edit): `app/config.py`, `app/core/types.py`, `app/db/models.py`,
`app/db/sqlite_safety.py`, `app/agent/events.py`.

## 0. Global code rules
- Python 3.12 venv at `backend/.venv` (deps already installed; **do not add dependencies**). Run tests with
  `cd backend && .venv/bin/pytest <files> -q`.
- Files ≤ 250 lines (hard max 300). Split into modules instead. Comments: one short line, only where needed.
- Type hints everywhere, Pydantic v2 models for data crossing module boundaries. No print(); use `structlog.get_logger()`.
- Never log secrets, passwords, tokens or raw PII. Never hard-code keys. Settings via `get_settings()`.
- Identifiers from users/LLM are validated against introspected schema before being placed in SQL; values are bound params.
- Tests use temp dirs/DBs (`tmp_path`), never `backend/var/` or network.

## 1. Data layer (`data/`, `app/db/sandbox.py`) — task B1
- `python data/seed_retail.py --out data/textql_retail.sqlite --seed 42` → 18 tables (regions, countries, stores,
  departments, employees, customer_segments, customers, suppliers, product_categories, products, inventory, promotions,
  orders, order_items, payments, shipments, returns, support_tickets). customers≈5k, products≈500, orders≈50k,
  order_items≈150k, dates 2023-01-01..2026-06-30, seasonality, some NULLs, short codes (region `S`=South, order status
  `D`=delivered...), PII-like columns (customer email/phone). Stdlib only. Deterministic per seed.
- `data/schema_docs.yaml`:
  ```yaml
  tables: {<table>: {description: str, columns: {<col>: {description: str, pii: bool (optional)}}}}
  glossary: [{term: str, definition: str, sql_hint: str}]          # ≥12 terms
  verified_queries: [{question: str, sql: str}]                     # ≥15, all execute on the seed DB
  ```
- `python data/load_school.py` → `data/school.sqlite` from `data/school_dataset.sql`.
- Sandbox templates in `data/templates/`: `templates.yaml` (`[{id, name, description, file, icon}]`), `starter.sql`
  (the user-editable premade DB: ~6 tables, realistic rows, short header comment), `school.sql`, `saas_metrics.sql`,
  `inventory_iot.sql`, and `blank` (no file).
- `app/db/sandbox.py`:
  ```python
  class TemplateInfo(BaseModel): id: str; name: str; description: str; icon: str = "database"
  class SnapshotInfo(BaseModel): id: str; label: str; created_at: datetime; size_bytes: int
  class SandboxInfo(BaseModel): id: str; name: str; template: str; owner: str; created_at: datetime
      size_bytes: int; tables: int; snapshots: list[SnapshotInfo]
  class SandboxError(Exception)
  class SandboxManager:
      def __init__(self, root: Path, templates_dir: Path, max_per_user: int = 10, max_mb: int = 200)
      def list_templates(self) -> list[TemplateInfo]
      def create(self, owner: str, name: str, template: str = "starter") -> SandboxInfo
      def create_from_sql(self, owner: str, name: str, sql_text: str) -> SandboxInfo
      def clone_db(self, owner: str, name: str, source_path: Path) -> SandboxInfo   # sqlite backup API
      def list(self, owner: str | None = None) -> list[SandboxInfo]                   # None = all (admin)
      def get(self, sandbox_id: str) -> SandboxInfo                                   # SandboxError if missing
      def db_path(self, sandbox_id: str) -> Path
      def snapshot(self, sandbox_id: str, label: str = "") -> SnapshotInfo
      def restore(self, sandbox_id: str, snapshot_id: str) -> None
      def delete(self, sandbox_id: str) -> None
      def export_sql(self, sandbox_id: str) -> str                                    # iterdump
  ```
  Layout `<root>/<id>/{db.sqlite, meta.json, snapshots/<snap>.sqlite}`. Sandbox ids: `sbx-<slug>-<6 hex>`, validated by
  `^sbx-[a-z0-9-]{1,40}-[0-9a-f]{6}$` before any path use (path traversal). Scripts run on a raw sqlite3 connection with
  `install_guards(conn, allow_writes=True)` + `set_deadline(conn, 30)`. Enforce per-user count and size limits.

## 2. SQL safety layer (`app/db/*`, `app/tools/sql_*`) — task B2 (critical)
```python
# app/db/connection.py
def get_engine(url: str, *, readonly: bool = True) -> Engine
#   sqlite: creator opens sqlite3.connect("file:<path>?mode=ro", uri=True) when readonly, else mode=rw;
#   every connection gets install_guards(conn, allow_writes=not readonly). Postgres: default_transaction_read_only=on
#   + statement_timeout; MySQL: SET SESSION TRANSACTION READ ONLY. NullPool or small pool; check_same_thread=False.
def sqlite_url(path: Path) -> str
# app/db/introspect.py
def list_tables(engine) -> list[str]
def get_schema(engine, tables: list[str] | None = None, with_row_counts: bool = False) -> list[TableSchema]
def sample_rows(engine, table: str, n: int = 3) -> QueryResult           # table validated against list_tables
def schema_fingerprint(schemas: list[TableSchema]) -> str                 # sha256 of names/columns/types
def apply_docs(schemas, docs: dict) -> list[TableSchema]                  # fill description/pii from schema_docs.yaml dict
# app/db/registry.py
class DatasourceRegistry:
    def __init__(self, primaries: dict[str, tuple[str, str, str]],           # id -> (name, url, description)
                 sandbox_path: Callable[[str], Path | None],                 # sandbox id -> db path or None
                 sandbox_list: Callable[[str | None], list[tuple[str, str, str]]])  # owner -> [(id, name, owner)]
    def list(self, user: UserCtx) -> list[Datasource]          # primaries + user's sandboxes (admin: all)
    def get(self, ds_id: str, user: UserCtx) -> Datasource     # KeyError unknown; PermissionError not owner
    def engine(self, ds_id: str, user: UserCtx, *, write: bool = False) -> Engine
    #   write=True only for kind=="sandbox" and user.can_write, else PermissionError. Engines cached per (id, write).
    def schema(self, ds_id: str, user: UserCtx, refresh: bool = False) -> tuple[list[TableSchema], str]
    def invalidate(self, ds_id: str) -> None                   # drop cached engine + schema (after writes/restore)
# app/db/dialects.py
def transpile(sql: str, source: Dialect = "sqlite", target: Dialect = "postgres") -> TranspileResult
def test_on_target(sql: str, target: Dialect, url: str | None) -> TranspileResult  # EXPLAIN on live target if url
# app/tools/sql_guard.py
def validate_sql(sql: str, schema: list[TableSchema], dialect: str = "sqlite",
                 allowed_tables: set[str] | None = None, max_rows: int = 1000,
                 mode: Literal["read", "write"] = "read") -> ValidationResult
# app/tools/sql_exec.py
def explain_sql(engine, sql: str, approval_row_threshold: int = 400_000) -> PlanResult
def run_sql(engine, sql: str, schema: list[TableSchema], *, timeout_s: float = 10, max_rows: int = 1000,
            allowed_tables: set[str] | None = None) -> QueryResult     # validates first; SqlSafetyError if invalid
def execute_write(engine, sql: str, schema: list[TableSchema], *, timeout_s: float = 10) -> WriteResult
```
Read mode: exactly one statement; root SELECT/UNION/WITH-SELECT; reject anywhere in AST Insert/Update/Delete/Drop/
Create/Alter/Merge/Command/Pragma/Attach/Detach/Transaction/Set/Use, writable CTEs, `load_extension`/`readfile`/
`writefile`/`sqlite_*` admin funcs; every table + column exists (CTE names and aliases resolved) and is within
`allowed_tables`; LIMIT injected or clamped to `max_rows`. Write mode (sandboxes only): ≤20 statements; allows
INSERT/UPDATE/DELETE/CREATE TABLE|INDEX|VIEW/ALTER TABLE/DROP TABLE|INDEX|VIEW/SELECT; still rejects ATTACH, PRAGMA,
VACUUM, load_extension, triggers, `sqlite_master` writes; sets `destructive` for DROP and DELETE/UPDATE without WHERE.
Execution: SQLite deadline via `set_deadline`, `fetchmany(max_rows+1)` → `truncated`; writes run in one transaction,
rollback on error. Values in rows JSON-safe (bytes → hex string, Decimal → float, dates → iso).

## 3. Retrieval + memory (`app/retrieval/*`, `app/memory/*`) — task B4
```python
# app/retrieval/docs.py
class SchemaDocs(BaseModel): tables: dict; glossary: list[dict]; verified_queries: list[dict]
def load_docs(path: Path) -> SchemaDocs                     # missing file → empty docs
# app/retrieval/models.py
class TableHit(BaseModel): table: str; score: float; description: str = ""; matched_columns: list[str] = []
class GlossaryHit(BaseModel): term: str; definition: str; sql_hint: str | None = None; score: float
class ExampleHit(BaseModel): question: str; sql: str; score: float; source: Literal["seed", "verified"]
# app/retrieval/search.py
class Retriever:
    def __init__(self, persist_dir: Path, use_embeddings: bool = True)  # Chroma default embedder; BM25-only fallback
    def index_datasource(self, ds_id: str, schemas: list[TableSchema], docs: SchemaDocs | None, fingerprint: str) -> bool
    def search_tables(self, ds_id: str, question: str, k: int = 20, allowed_tables: set[str] | None = None) -> list[TableHit]
    def lookup_glossary(self, query: str, k: int = 3) -> list[GlossaryHit]
    def find_similar_queries(self, ds_id: str, question: str, k: int = 3) -> list[ExampleHit]
    def add_verified_query(self, ds_id: str, question: str, sql: str) -> None
# hybrid = BM25 (rank_bm25) + vector, merged with reciprocal-rank fusion; FK neighbours of top hits get a small boost.
# app/retrieval/values.py
def get_column_values(engine, schema: list[TableSchema], table: str, column: str, hint: str | None = None,
                      limit: int = 20) -> list[str]           # identifiers validated; TTL-cached; LIKE hint bound param
# app/memory/store.py
def open_store(path: Path) -> BaseStore                       # langgraph SqliteStore, setup() called
class UserPrefs(BaseModel): verbosity: Literal["brief","normal","detailed"] = "normal"
    chart_preference: Literal["auto","bar","line","pie","table"] = "auto"; default_datasource: str | None = None
    dialect: Dialect = "sqlite"; show_trace: bool = True; custom_instructions: str = ""   # ≤500 chars
class Episode(BaseModel): question: str; sql: str | None = None; success: bool; error: str | None = None
    feedback: Literal["up","down"] | None = None; note: str | None = None; ts: datetime
class MemoryService:
    def __init__(self, store: BaseStore)
    def get_prefs(self, user_id: int) -> UserPrefs;  def set_prefs(self, user_id: int, prefs: UserPrefs) -> None
    def remember_fact(self, user_id: int, text: str, source: str = "chat") -> str          # returns key
    def recall_facts(self, user_id: int, query: str, k: int = 5) -> list[str]
    def list_facts(self, user_id: int) -> list[dict]; def forget_fact(self, user_id: int, key: str) -> None
    def record_episode(self, ds_id: str, ep: Episode) -> str
    def recall_episodes(self, ds_id: str, question: str, k: int = 3) -> list[Episode]       # BM25 over stored
    def add_procedure(self, ds_id: str, rule: str, source: str = "feedback") -> None        # learned SQL rules
    def get_procedures(self, ds_id: str, k: int = 10) -> list[str]
```
Namespaces: `("users", str(uid), "prefs"|"facts")`, `("episodes", ds_id)`, `("procedures", ds_id)`.

## 4. Security + app store (`app/security/*`, `app/store/*`) — task B6 (critical)
```python
# app/store/models.py (SQLAlchemy 2 declarative): User(id, username uq, password_hash, role, allowed_tables JSON|None,
#   disabled, created_at) · Thread(id uuid str, user_id, title, datasource_id, created_at, updated_at)
#   Run(id uuid str, thread_id, user_id, datasource_id, question, status, sql, error, intent, tokens_in, tokens_out,
#   cost_usd, latency_ms, retries, models JSON, created_at) · Feedback(id, run_id, user_id, rating, comment, created_at)
#   AuditEvent(id, ts, user_id|None, username, action, target, detail JSON, ip, prev_hash, hash)
# app/store/db.py: init_db(url) creates tables; session_scope() contextmanager; get_session() FastAPI dep
# app/store/repo.py: plain functions taking a Session:
#   users: create_user, get_user, get_user_by_username, list_users, update_user, ensure_admin(settings) -> str|None
#     (creates admin if none; returns generated password when TEXTQL admin_password unset, else None)
#   threads: create_thread, list_threads(user_id), get_thread(user_id, id) (None if not owner), rename/delete/touch
#   runs: start_run, finish_run(run_id, **fields), list_runs(user_id|None, limit), get_run
#   metrics_summary(s, hours=24) -> {runs, success_rate, p50_ms, p95_ms, tokens_in, tokens_out, cost_usd,
#     by_status{}, by_intent{}, by_model{}, timeline:[{bucket, runs, errors, p95_ms}]}
#   feedback: add_feedback(run_id, user_id, rating, comment)
# app/security/audit.py: audit(s, action, *, user=None, target="", detail=None, ip=None) -> AuditEvent
#   hash = sha256(prev_hash + canonical json); list_audit(s, limit, action=None); verify_chain(s) -> (ok, broken_id)
# app/security/passwords.py: hash_password, verify_password (pwdlib argon2); password policy ≥10 chars
# app/security/tokens.py: create_session_token(user) / decode_session_token -> dict;
#   issue_approval_token(user_id, ds_id, sql) / verify_approval_token(token, user_id, ds_id, sql) -> bool
#   (HMAC-SHA256 over user|ds|sha256(sql)|exp, 5 min TTL, single use via in-memory used-set)
# app/security/auth.py (FastAPI deps): SESSION_COOKIE="textql_session" (httpOnly, SameSite=Strict), CSRF_COOKIE=
#   "textql_csrf" (readable) + header "X-CSRF-Token" required on POST/PUT/PATCH/DELETE;
#   set_session_cookies(response, user) / clear_session_cookies(response); get_current_user -> UserCtx (401);
#   require_role(*roles) -> dependency; ws_user(websocket) -> UserCtx|None (cookie + Origin allow-list check)
# app/security/rbac.py: PERMISSIONS = {"viewer": {"ask","read"}, "analyst": {+"sandbox","write","upload","terminal"},
#   "admin": {+"users","audit","evals"}}; has_perm(user, perm); allowed_tables(user) -> set[str] | None
# app/security/ratelimit.py: limiter = slowapi Limiter(key_func=user-or-ip)
# app/security/headers.py: SecurityHeadersMiddleware (CSP self, frame-ancestors none, nosniff, referrer, permissions)
# app/security/injection.py: class InjectionReport(score: float, flags: list[str]); scan_text(text) -> InjectionReport
#   wrap_untrusted(label, text, max_chars=4000) -> str   # fenced, delimiter-escaped "<untrusted:label>...</untrusted>"
#   clean_user_text(text, max_chars=4000) -> str        # strip control chars / zero-width
# app/security/pii.py: redact_text(text) -> str (emails, phones, cards, IBAN-ish); mask_rows(columns, rows, pii_cols)
# app/security/netguard.py: async safe_fetch(url, max_bytes=1_000_000, timeout=10) -> FetchResult(url, status,
#   content_type, text, title) ; blocks non-http(s), private/loopback/link-local/metadata IPs (resolve + re-check on
#   every redirect, max 3), caps size; HTML → text via trafilatura.
```

**B6 as built (authoritative over the sketch above):** `ensure_admin(s, settings)`; `create_user(s, username, password,
role, allowed_tables=None)`; `create_thread(s, user_id, datasource_id, title="New chat")`; `start_run(s, user_id,
datasource_id, question, thread_id, run_id)`; extra `authenticate(s, username, password) -> User|None`,
`to_ctx(User) -> UserCtx`, `netguard.FetchError`. CSRF cookie = HMAC of the session jti. `ws_user` rejects a missing
Origin. The API must add `SlowAPIMiddleware` + the slowapi exception handler for `limiter` defaults to apply.

## 5. Agent tools + multimodal (`app/tools/*`, `app/multimodal/*`) — task B3b
```python
# app/tools/chart.py: make_chart(columns, rows, question: str = "", preference: str = "auto") -> ChartSpec  (deterministic)
# app/tools/compute.py: compute_over_rows(columns, rows, sql: str) -> QueryResult   # loads rows into :memory: sqlite
#   with install_guards(allow_writes=False after load), deadline 3s; evaluate_expression(expr: str) -> float (simpleeval)
# app/tools/web.py: async web_search(query, k=5) -> list[{title, url, snippet}] (ddgs; disabled when
#   settings.web_access_enabled False); async fetch_page(url) -> FetchResult via netguard; all text passed through
#   injection.wrap_untrusted before it reaches an LLM.
# app/multimodal/vision.py: async describe_image(path: Path, prompt: str) -> str  # Groq vision chat, base64 data URL
# app/multimodal/documents.py: extract_text(path) -> str (pdf/txt/md/sql), read_table(path) -> (columns, rows)
#   (csv/xlsx via pandas, ≤50k rows), import_table(engine_rw, table_name, columns, rows) -> int  (identifier sanitized)
# app/multimodal/uploads.py: save_upload(user_id, filename, data: bytes) -> AttachmentRef  (magic-byte sniffing,
#   extension allow-list, size cap, random file names under settings.uploads_dir/<user_id>/); resolve(user_id, id) -> Path
# app/tools/agent_tools.py: build_tools(ctx: ToolContext) -> list[BaseTool]   # LangChain @tool wrappers:
#   search_tables, get_schema, get_column_values, lookup_glossary, find_similar_queries, validate_sql, explain_sql,
#   show_on_schema, preview_schema_change, run_sql, compute, make_chart, web_search, fetch_page, shell
#   `agent/research.py` binds a read-only subset. (ToolContext = dataclass with user, ds_id,
#   registry, retriever, settings, shell_runner: Callable[[str], Awaitable[str]] | None). Tools return compact JSON
#   strings, truncated to 4k chars; each tool checks rbac (web/shell need "ask"/"terminal").
```

**B3b as built:** `describe_image` returns text already wrapped by `wrap_untrusted`; `web_search` items carry
`flags`; `fetch_page` returns `WebPage` (FetchResult + flags, wrapped text). `ToolContext(user, ds_id, registry,
retriever, settings, shell_runner=None, memory=None, question="", chart_preference="auto", last_result=None)`;
`run_sql` stores its result in `ctx.last_result` for `compute`/`make_chart`. Tool errors return `{"error": ...}` JSON.
Extras: `documents.sanitize_identifiers`, `uploads.metadata(user_id, id)`, `UploadError`, `MultimodalUnavailable`.

## 6. Agent (`app/agent/*`) — task B3a (critical)
```python
# app/agent/deps.py
@dataclass
class AgentDeps: settings; registry: DatasourceRegistry; retriever: Retriever; memory: MemoryService;
    sandboxes: SandboxManager; docs: dict[str, SchemaDocs]; session_factory (app.store.db.session_scope)
# Wiring lives in app/bootstrap.py (integrator): build_container(), index_datasource(), index_primaries(),
# `async with open_agent(container) as agent` (AsyncSqliteSaver). API, evals and shell all use it.
# app/agent/service.py
class AgentService:
    def __init__(self, deps: AgentDeps, checkpointer, model_factory=None)   # model_factory for tests
    async def astream(self, *, thread_id: str, user: UserCtx, datasource_id: str, message: str | None = None,
                      resume: dict | None = None, attachments: list[AttachmentRef] = []) -> AsyncIterator[AgentEvent]
    async def thread_state(self, thread_id: str) -> dict   # {messages:[{role, content, meta}], interrupt: {...}|None}
    async def checkpoints(self, thread_id: str) -> list[dict]   # [{id, ts, node, step}]
    async def fix_sql(self, user, ds_id, sql, error) -> dict     # {sql, explanation}
    async def explain_sql(self, user, ds_id, sql) -> dict        # {explanation, steps:[...]}
    async def shell_ask(self, user, ds_id, question) -> AsyncIterator[AgentEvent]   # used by the terminal `ask`
```
Events: `app/agent/events.py` helper `ev(type, **data)`. **Payload shapes are canonical in
`frontend/src/lib/event-types.ts`** (chart = `{spec: ChartSpec}`, tables = `{tables: [names], columns, scores,
reasons}`, answer = `{text, confidence, caveats, followups, sources, sql, run_id}`, done.status ∈ completed|
interrupted|failed|cancelled). Emit exactly those keys.
Interrupt resume payloads: clarify `{answer: str}`; approve_query `{approved: bool}`; approve_write
`{approved: bool, sql?: str}`. Without `groq_api_key` the service streams a `error` event with `recoverable=True` and
`code="llm_unavailable"`, plus table suggestions from retrieval (manual mode).

## 7. Shell + evals (`app/shell/*`, `backend/evals/*`) — task B7
```python
# app/shell/session.py
class ShellSession:
    def __init__(self, user: UserCtx, registry, sandboxes: SandboxManager, agent: AgentService | None,
                 ds_id: str | None = None)
    def banner(self) -> str;  def prompt(self) -> str          # ANSI strings, \r\n line endings
    async def handle(self, line: str) -> AsyncIterator[str]    # yields ANSI chunks
    async def run_command(self, command: str) -> str           # non-interactive (agent `shell` tool), no ANSI
```
Local mode prompt `textql:~$` with `ssh <user>@<datasource>`, `ls`, `help`, `clear`. Connected mode: SQL (multi-line
until `;`), `.tables`/`\dt`, `.schema [t]`/`\d t`, `.mode table|csv|json|line`, `.timer on|off`, `.explain <sql>`,
`.transpile <postgres|mysql> <sql>`, `ask <question>` (streams agent trace + answer; its questions are answered at
`answer>`), `snapshot [label]`,
`restore <id>`, `history`, `exit`. Writes: guard mode=write, primaries refused; shows statements + "Type 'yes' to
apply" → next line `yes` executes (HITL), anything else cancels. In enterprise workspaces writes and `restore`
need a single-use passkey instead (`shell/approval.py`). All commands audited via callback.
The same `ShellSession` backs the web terminal and the SSH server (`app/sshd`, asyncssh, 127.0.0.1:`SSH_PORT`,
app accounts with `terminal` permission; `unlock` reads the employee passkey with echo off).
Evals: `evals/questions.jsonl` (60: easy/medium/hard/ambiguous, joins, aggregates, windows, dates; fields id,
question, gold_sql, difficulty, tags), `python -m evals.run [--limit N] [--offline]` → `evals/reports/latest.{json,md}`
with execution accuracy (result-set match, order-insensitive unless ORDER BY), table recall, hallucinated
tables/columns, retries, p50/p95 latency, tokens, cost. `--offline` scores gold vs gold (harness self-test).

## 8. HTTP API (`app/api/*`, `app/main.py`) — task B5
All JSON, prefix `/api`, cookie auth + CSRF (section 4), rate-limited, every mutating call audited.
```
POST /auth/login {username,password} -> {user}        POST /auth/logout        GET /auth/me -> {user, permissions}
GET/POST /users (admin) · PATCH /users/{id} (admin)
GET /datasources -> Datasource[] · GET /datasources/{id}/schema -> {tables: TableSchema[], fingerprint}
GET /datasources/{id}/tables/{table}/sample -> QueryResult
GET /sandboxes/templates · GET /sandboxes · POST /sandboxes {name, template} · POST /sandboxes/import (multipart
  file .sql|.sqlite|.csv|.xlsx, name) · POST /sandboxes/clone {name, source_id} · DELETE /sandboxes/{id}
  · POST /sandboxes/{id}/snapshots {label} · POST /sandboxes/{id}/restore {snapshot_id} · GET /sandboxes/{id}/export
GET /threads · POST /threads {datasource_id, title?} · GET /threads/{id} -> {thread, messages, interrupt}
  · PATCH /threads/{id} {title} · DELETE /threads/{id} · GET /threads/{id}/checkpoints
POST /threads/{id}/messages {message, attachments?: AttachmentRef[]} -> text/event-stream (AgentEvent)
POST /threads/{id}/resume {payload} -> text/event-stream · POST /threads/{id}/cancel -> {cancelled}
POST /sql/run {datasource_id, sql, approval_token?} -> {result: QueryResult} | {write: WriteResult}
  | 409 {needs_approval: true, approval_token, validation, statements} (writes on sandboxes)
POST /sql/validate {datasource_id, sql} -> ValidationResult · POST /sql/plan {datasource_id, sql} -> PlanResult
POST /sql/fix {datasource_id, sql, error} -> {sql, explanation} · POST /sql/explain {datasource_id, sql} -> {...}
POST /sql/transpile {sql, source, target, test?: bool} -> TranspileResult
POST /uploads (multipart file) -> AttachmentRef · POST /uploads/{id}/import {sandbox_id, table} -> {rows}
POST /runs/{run_id}/feedback {rating: "up"|"down", comment?} · GET /runs?limit= -> Run[]
GET/PUT /me/preferences (UserPrefs) · GET /me/memory -> facts[] · DELETE /me/memory/{key}
GET /metrics/summary?hours=24 · GET /audit?limit=&action= (admin) · GET /audit/verify (admin)
GET /evals/latest · POST /evals/run (admin, background) · GET /health -> {ok, llm, datasources, index}
WS /ws/terminal?ds=<id> : client {type:"input", data:line} | {type:"ping"}; server {type:"output", data:ansi} |
  {type:"prompt", data} | {type:"exit"}
```
SSE: `sse_starlette.EventSourceResponse`, events `AgentEvent.sse()`, heartbeat 15s; client disconnect cancels run.
Running streams tracked per thread in `app/api/runs_registry.py` so `/cancel` can cancel the asyncio task.
`app/main.py`: app factory, lifespan builds singletons (settings, init_db, ensure_admin → log generated password once
to stdout, registry, sandbox manager, retriever + index primaries in a background thread, memory store,
AsyncSqliteSaver, AgentService), CORS (settings.cors_origins, credentials), security headers, limiter, routers.

## 9. Frontend (`frontend/`) — tasks F1–F4
Stack (all installed by F1): React 19, Vite, TypeScript strict, Tailwind v4, shadcn/ui (radix), Aceternity UI +
React Bits + Magic UI components (pulled via shadcn registry URLs), motion, lucide-react, @tanstack/react-query,
@tanstack/react-table, zustand, react-router, @monaco-editor/react, @xyflow/react + @dagrejs/dagre, html-to-image,
recharts, @xterm/xterm + addons fit/web-links, @microsoft/fetch-event-source, sonner, cmdk, react-markdown +
remark-gfm, react-resizable-panels, zod, @fontsource-variable/geist + geist-mono (or JetBrains Mono).
Rules: feature styling in co-located `.css` files (Tailwind `@apply` with `@reference "@/index.css";` or plain CSS
vars); no `style={{}}` except computed values; className lists ≤ ~8 utilities else move to CSS. Components ≤ 250
lines. `npm run build` and `npm run lint` must pass. Vite proxies `/api` and `/ws` to `http://localhost:8000`.
Layout: `src/lib/{api.ts, sse.ts, types.ts, utils.ts}`, `src/stores/{session.ts, workspace.ts, chat.ts}`,
`src/components/{ui,fx,layout}/`, `src/features/{auth,chat,workbench,schema,terminal,sandboxes,observability,
settings,admin,evals}/`, `src/pages/`. Theme: dark-first "terminal-luxe": near-black canvas, grid/dot background,
cyan→violet accent gradient, glass panels, mono for code/metrics, subtle motion; light theme supported.
