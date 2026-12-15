# TextQL MCP server

MCP server over stdio: read-only, plus approval-gated write proposals. Tools: `list_workspaces`, `get_schema`, `search_tables`, `validate_query`,
`run_query`, `explain_plan`, `transpile_sql`, `ask_textql`. Resource: `textql://workspace/{id}/schema`.
Prompts: `analyze_table`, `explore_workspace`, `design_from_requirements`.

## Run
`cd backend && TEXTQL_MCP_USER=admin .venv/bin/python -m app.mcp.server`

## Client config (Claude Desktop / Claude Code)
```json
{"mcpServers": {"textql": {
  "command": "/abs/path/backend/.venv/bin/python",
  "args": ["-m", "app.mcp.server"],
  "cwd": "/abs/path/backend",
  "env": {"TEXTQL_MCP_USER": "admin"}}}}
```

## Safety
- The identity is always capped at `viewer`, whatever the account's real role. The only write-capable tools are `propose_write` and `propose_dummy_data` (Faker rows for one table, FK-aware, 1-200 rows). Each one stores a validated, pending proposal (30 min TTL, max 20 pending) and never applies it. A human with the `write` permission approves or rejects it via `/api/mcp/proposals`; approval re-validates with the approver's ACL, snapshots, then executes. `proposal_status` reports the outcome. Protected tables are always refused; every step is audited as `mcp.*`.
- Every query passes the SQL guard (SELECT/WITH only), the table ACL, timeout, row cap and PII masking.
- Protected security tables are hidden. Each call is audited as `mcp.<action>`.
- `ask_textql` never applies changes: approval prompts come back as `needs_approval`. Workforce needs an agent unlock.

## Output
`run_query`, `explain_plan` and `list_workspaces` return Markdown (tables, row count footer, the SQL that ran) instead of raw JSON.

## Studio replay
`run_query`, `explain_plan`, `propose_write` and `ask_textql` each save a trace to `var/traces/<run_id>.json`
(question `MCP <tool>: ...`, thread `mcp`). Admins can list and replay them in Studio like any agent run.
Steps cover api, guard, database, human (proposals) and answer; SQL text is redacted and clipped. Tracing is best-effort.
