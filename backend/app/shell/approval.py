"""Second factor for console changes in enterprise workspaces: the same single-use passkey as chat."""
from __future__ import annotations

import asyncio
import uuid
from typing import TYPE_CHECKING, Any

from app.agent.operation_policy import ENTERPRISE_TEMPLATES
from app.core.types import UserCtx
from app.workspaces.access import AccessError, access_for
from app.workspaces.approvals import consume_action, finish_action, issue_action, make_passkey

if TYPE_CHECKING:
    from app.shell.session import ShellSession

KEY_WORD = "passkey"


def _managed(shell: ShellSession) -> bool:
    assert shell.ds is not None
    return shell.sandboxes.get(shell.ds.id).template in ENTERPRISE_TEMPLATES


def _operator(shell: ShellSession) -> UserCtx:
    assert shell.ds is not None
    if shell.ds.workspace_profile != "workforce":
        return shell.user.model_copy(update={"agent_access": None})
    identity = access_for(shell.ds.id, shell.user)
    if identity is None:
        raise AccessError("Unlock your employee agent first (in Chat, or 'unlock' over SSH).")
    return shell.user.model_copy(update={"agent_access": identity})


def _open(shell: ShellSession, sql: str) -> dict[str, Any]:
    if not _managed(shell):
        return {}
    user, thread = _operator(shell), f"console-{uuid.uuid4().hex}"
    action = issue_action(settings=shell.settings, user=user, datasource_id=shell.ds.id, thread_id=thread,
                          sql=sql, channel="terminal")
    return {"action_id": action, "thread_id": thread}


async def request(shell: ShellSession, pending: dict[str, Any]) -> str:
    """Hold `pending` until the human confirms it; returns the instruction to print."""
    try:
        pending |= await asyncio.to_thread(_open, shell, pending["sql"])
    except AccessError as exc:
        return shell.st.red(f"ERROR:  {exc}")
    shell.pending = pending
    if "action_id" in pending:
        return shell.st.bold(f"Type '{KEY_WORD}' for a one-time passkey, then paste it to apply. "
                             "Anything else cancels.")
    return shell.st.bold("Type 'yes' to apply, anything else cancels.")


async def issue_key(shell: ShellSession, pending: dict[str, Any]) -> str:
    try:
        key, lifetime = await asyncio.to_thread(
            lambda: make_passkey(shell.settings, _operator(shell), pending["action_id"]))
    except AccessError as exc:
        return shell.st.red(f"ERROR:  {exc}")
    shell.pending = pending
    return f"One-time passkey (valid {lifetime // 60} min, single use): {shell.st.cyan(key)}"


async def confirmed(shell: ShellSession, pending: dict[str, Any], answer: str) -> bool:
    if "action_id" not in pending:
        return answer.lower() == "yes"

    def consume() -> bool:
        return consume_action(settings=shell.settings, user=_operator(shell), datasource_id=shell.ds.id,
                              thread_id=pending["thread_id"], sql=pending["sql"], channel="terminal",
                              action_id=pending["action_id"], passkey=answer)

    try:
        return await asyncio.to_thread(consume)
    except (AccessError, PermissionError):
        return False


async def finished(shell: ShellSession, pending: dict[str, Any], success: bool) -> None:
    if "action_id" in pending:
        await asyncio.to_thread(lambda: finish_action(settings=shell.settings, user=_operator(shell),
                                                      action_id=pending["action_id"], success=success))
