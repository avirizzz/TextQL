"""Defense-in-depth for raw sqlite3 connections: authorizer, extension lock, timeout."""
from __future__ import annotations

import sqlite3
import time

# Always denied, even in writable sandboxes
_ALWAYS_DENY = {
    sqlite3.SQLITE_ATTACH,
    sqlite3.SQLITE_DETACH,
}
_WRITE_ACTIONS = {
    sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE,
    sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_CREATE_INDEX, sqlite3.SQLITE_CREATE_VIEW,
    sqlite3.SQLITE_CREATE_TRIGGER, sqlite3.SQLITE_DROP_TABLE, sqlite3.SQLITE_DROP_INDEX,
    sqlite3.SQLITE_DROP_VIEW, sqlite3.SQLITE_DROP_TRIGGER, sqlite3.SQLITE_ALTER_TABLE,
    sqlite3.SQLITE_CREATE_TEMP_TABLE, sqlite3.SQLITE_CREATE_TEMP_INDEX,
    sqlite3.SQLITE_CREATE_TEMP_VIEW, sqlite3.SQLITE_CREATE_TEMP_TRIGGER,
    sqlite3.SQLITE_DROP_TEMP_TABLE, sqlite3.SQLITE_DROP_TEMP_INDEX,
    sqlite3.SQLITE_DROP_TEMP_VIEW, sqlite3.SQLITE_DROP_TEMP_TRIGGER,
    sqlite3.SQLITE_REINDEX, sqlite3.SQLITE_ANALYZE,
    sqlite3.SQLITE_CREATE_VTABLE, sqlite3.SQLITE_DROP_VTABLE,
    sqlite3.SQLITE_SAVEPOINT, sqlite3.SQLITE_TRANSACTION,
}
# Read-only PRAGMAs that introspection needs
_SAFE_PRAGMAS = {"table_info", "table_xinfo", "foreign_key_list", "index_list", "index_info",
                 "foreign_key_check", "integrity_check", "quick_check"}
_BLOCKED_FUNCS = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer"}


def _authorizer(allow_writes: bool):
    def check(action, arg1, arg2, _db, _trigger):
        if action in _ALWAYS_DENY:
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_PRAGMA:
            return sqlite3.SQLITE_OK if (arg1 or "").lower() in _SAFE_PRAGMAS and arg2 is None \
                else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in _BLOCKED_FUNCS:
            return sqlite3.SQLITE_DENY
        if action in _WRITE_ACTIONS and not allow_writes:
            # Transactions are harmless on read-only connections
            if action in (sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_SAVEPOINT):
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    return check


def install_guards(conn: sqlite3.Connection, *, allow_writes: bool) -> None:
    """Lock a raw sqlite3 connection down. Call once per new connection."""
    try:
        conn.enable_load_extension(False)
    except AttributeError:
        pass  # Python built without extension support
    conn.set_authorizer(_authorizer(allow_writes))
    if hasattr(conn, "setlimit"):
        conn.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 50_000_000)
        conn.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 100_000)


def set_deadline(conn: sqlite3.Connection, timeout_s: float | None) -> None:
    """Abort any statement still running after timeout_s (None clears)."""
    if timeout_s is None:
        conn.set_progress_handler(None, 0)
        return
    deadline = time.monotonic() + timeout_s
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
