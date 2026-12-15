# TextQL MCP server

Read-only MCP server over stdio. Tools: `list_workspaces`, `get_schema`, `search_tables`, `validate_query`,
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
- The identity is always capped at `viewer`, whatever the account's real role. No write tools exist.
- Every query passes the SQL guard (SELECT/WITH only), the table ACL, timeout, row cap and PII masking.
- Protected security tables are hidden. Each call is audited as `mcp.<action>`.
- `ask_textql` never applies changes: approval prompts come back as `needs_approval`. Workforce needs an agent unlock.
