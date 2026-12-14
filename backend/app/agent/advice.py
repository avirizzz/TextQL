"""Design advice: review the schema or plan for the future, preview the proposed DDL on the diagram."""
from __future__ import annotations

import asyncio

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field

from app.agent.deps import emit, run_ctx
from app.agent.grounding import documented
from app.agent.operation_nodes import _context_tables, render_schema
from app.agent.operation_policy import validate_operation, visible_schema, write_tier
from app.agent.prompts.operations import ADVISE
from app.agent.state import AgentState
from app.security.injection import wrap_untrusted
from app.tools.schema_diff import changes_payload
from app.tools.sql_guard import validate_sql


class Suggestion(BaseModel):
    model_config = ConfigDict(extra="ignore")
    title: str
    why: str = ""


class Advice(BaseModel):
    model_config = ConfigDict(extra="ignore")
    summary: str = ""
    suggestions: list[Suggestion] = Field(default_factory=list)
    proposed_sql: str = ""


async def advise(state: AgentState) -> AgentState:
    ctx = run_ctx()
    schema = await asyncio.to_thread(visible_schema, ctx)
    if not ctx.llm.available:
        return {"direct": "Design advice needs the AI to be configured."}
    focus = await asyncio.to_thread(_context_tables, ctx, state["question"], schema)
    shown = await asyncio.to_thread(documented, ctx, schema if len(schema) <= 20 else focus)
    content = (f"Dialect: {ctx.dialect()}\n{wrap_untrusted('request', state['question'], 3000)}\n"
               f"{wrap_untrusted('schema', render_schema(shown), 14000)}")
    advice = await ctx.llm.structured("generate", Advice, [SystemMessage(content=ADVISE), HumanMessage(content=content)])
    sql = advice.proposed_sql.strip().rstrip(";")
    if sql:
        check = validate_sql(sql, schema, ctx.dialect(), ctx.acl, ctx.settings.sql_max_rows, mode="write")
        try:
            if not check.ok or check.destructive:
                raise ValueError("unsafe proposal")
            validate_operation(sql, check, schema, "personal")
        except ValueError:
            sql = ""  # never present SQL that would not pass the guard
    lines = [advice.summary.strip()] if advice.summary.strip() else []
    lines += [f"{i}. **{s.title.strip()}** — {s.why.strip()}" for i, s in enumerate(advice.suggestions[:6], 1)]
    if sql:
        changes = changes_payload(sql, ctx.dialect())
        emit("schema", mode="preview", changes=changes, tables=sorted({c["table"] for c in changes}),
             note="Suggested changes, not applied.")
        emit("sql", sql=sql, attempt=1, dialect=ctx.dialect(), plan=[s.title for s in advice.suggestions[:6]])
        tier = await asyncio.to_thread(write_tier, ctx, {})
        lines.append('The diagram shows the proposed changes. Say **"apply the suggested changes"** and I\'ll prepare '
                     "them for your approval." if tier == "personal" else
                     "This database can't be changed directly. Clone it in **Sandboxes** to try these changes safely.")
    else:
        emit("tables", tables=[t.name for t in focus])
    return {"direct": "\n".join(line for line in lines if line is not None).strip() or "No changes needed.",
            "proposal": sql}
