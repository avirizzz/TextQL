"""The signed-in user's saved instructions and corrections, fenced as data for SQL drafting."""
from app.agent.deps import RunCtx
from app.memory.store import procedure_scope
from app.security.injection import scan_text, wrap_untrusted


def user_notes(ctx: RunCtx) -> str:
    memory = ctx.deps.memory
    notes = [memory.get_prefs(ctx.user.id).custom_instructions]
    notes += memory.get_procedures(procedure_scope(ctx.ds_id, ctx.user.id), k=5)
    safe = [f"- {n.strip()}" for n in notes if n.strip() and not scan_text(n).suspicious]
    return "\n" + wrap_untrusted("user_notes", "\n".join(safe), 2000) if safe else ""
