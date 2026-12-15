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

## HTTP transport (web chat apps)
`cd backend && .venv/bin/python -m app.mcp.http` serves streamable HTTP at `http://127.0.0.1:8765/mcp`
(`MCP_HTTP_HOST`, `MCP_HTTP_PORT`). It needs no deploy of the TextQL frontend or API, only this process and the app DB.
- **Auth:** every request needs `Authorization: Bearer tqm_...`. Admins create tokens in Integrations > Web access
  (or `POST /api/mcp/tokens`). The plaintext is shown once; only a SHA-256 digest is stored. Tokens expire (1-90 days,
  default 30), can be revoked, max 10 active, and are audited (`mcp.token_create`, `mcp.token_revoke`).
- **Limits:** 10 bad tokens per IP in 5 min locks that IP out for the window (429); 120 requests/min per token.
- **Identity and writes:** same as stdio (`TEXTQL_MCP_USER`, capped at `viewer`; writes only via approval-gated proposals).
- **Host check:** DNS-rebinding guard accepts loopback and `MCP_PUBLIC_HOST` only. Set it to the tunnel hostname.
- **Exposing it:** the server only binds to loopback. To reach it from the web, run a tunnel yourself, e.g.
  `cloudflared tunnel --url http://127.0.0.1:8765` (or `ngrok http 8765`), set `MCP_PUBLIC_HOST=<tunnel host>`, restart,
  and use `https://<tunnel host>/mcp` with the bearer token. Treat the token like a password and revoke it when done.
- **Limit:** auth is a static bearer header. Clients that let you set headers (Claude Code, Cursor, MCP Inspector,
  API-level MCP connectors) work. Consumer web connectors that only offer OAuth (some ChatGPT/Claude/Gemini UI flows)
  would need an OAuth layer, which is not built yet.

## Output
`run_query`, `explain_plan` and `list_workspaces` return Markdown (tables, row count footer, the SQL that ran) instead of raw JSON.

## Studio replay
`run_query`, `explain_plan`, `propose_write` and `ask_textql` each save a trace to `var/traces/<run_id>.json`
(question `MCP <tool>: ...`, thread `mcp`). Admins can list and replay them in Studio like any agent run.
Steps cover api, guard, database, human (proposals) and answer; SQL text is redacted and clipped. Tracing is best-effort.
