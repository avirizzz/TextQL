"""Carry security tables forward when a workspace is restored, so used approvals can't be rewound."""
import sqlite3
from contextlib import closing
from pathlib import Path

# Passkey and approval ledgers inside a workspace; undo never rewrites them
KEEP_ON_RESTORE = frozenset({"critical_action_approvals", "employee_agent_passkeys"})


def carry_tables(staged: Path, current: Path, keep: frozenset[str] = KEEP_ON_RESTORE) -> None:
    """Replace `keep` tables in the staged copy with the rows of the current database."""
    with closing(sqlite3.connect(staged, isolation_level=None)) as db:
        db.execute("PRAGMA foreign_keys=OFF")
        db.execute("ATTACH DATABASE ? AS cur", (str(current),))
        db.execute("BEGIN")
        for name in sorted(keep):
            rows = db.execute("SELECT type, sql FROM cur.sqlite_master WHERE tbl_name=? AND sql IS NOT NULL "
                              "ORDER BY type != 'table'", (name,)).fetchall()
            if not rows:
                continue
            db.execute(f'DROP TABLE IF EXISTS main."{name}"')
            db.execute(rows[0][1])
            db.execute(f'INSERT INTO main."{name}" SELECT * FROM cur."{name}"')
            for _type, sql in rows[1:]:
                db.execute(sql)
        db.execute("COMMIT")
