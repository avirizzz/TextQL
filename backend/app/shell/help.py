"""Help table text."""
from __future__ import annotations

from app.db.models import QueryResult
from app.shell.ansi import Style
from app.shell.render import render_result

LOCAL = [
    ("ssh <user>@<datasource>", "connect to a workspace"),
    ("ls | \\l", "list datasources you can access"),
    ("whoami", "show current user, role and ACL"),
    ("history", "show command history"),
    ("clear", "clear the screen"),
    ("help", "this help"),
    ("exit | logout", "close the session"),
]
CONNECTED = [
    ("<SQL>;", "run SQL (multi-line until ';'); \\r cancels the buffer"),
    (".tables | \\dt", "list tables"),
    (".schema [t] | \\d t", "show columns and foreign keys"),
    (".mode table|csv|json|line", "choose output format"),
    ("\\x", "toggle expanded display"),
    (".timer on|off", "show elapsed time"),
    (".explain <sql>", "show the query plan"),
    (".transpile <postgres|mysql> <sql>", "translate SQL to another dialect"),
    ("<plain English>", "the agent does it: lookups run, changes wait for 'yes'"),
    ("snapshot [label] | restore <id>", "snapshots and undo (asks to confirm)"),
    ("unlock", "unlock your employee agent (real SSH only)"),
    ("ls | \\l", "list datasources"),
    ("whoami | history | clear", "session info"),
    ("exit | logout | \\q", "disconnect"),
]


def help_lines(connected: bool, st: Style) -> list[str]:
    rows = [[a, b] for a, b in (CONNECTED if connected else LOCAL)]
    res = QueryResult(columns=["command", "description"], rows=rows, row_count=len(rows))
    return render_result(res, st, width=110)[:-1]
