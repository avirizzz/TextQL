# TextQL

Agentic text-to-SQL platform built with LangChain and LangGraph: ask a question in plain English and get a
validated, read-only SQL query, the results, a chart and an explanation.

The frontend and core database components are built. The FastAPI entry point, remaining routes, agent
supervisor, and evaluation runner are in progress. See [the handoff](docs/HANDOFF.md) for the current status
and [the plan](docs/PLAN.md) for task ownership.

In **Database Workspace**, select a database to see its dialect, access mode, and schema. Search for a table
or a column, then choose **Inspect** for column details, foreign keys, and a row preview. From a table, open
its ER diagram or load a sample `SELECT` into the SQL editor. The workbench keeps a separate draft for each
database while you are signed in, and reopening a conversation selects its original database.
On narrow screens, use the **Chat** and **Workbench** buttons to give each view the full available width.

For local setup, run `make setup`. Set `GROQ_API_KEY` in `backend/.env` if you plan to use the agent once
the backend integration is complete. Check the current code with `make test`.
