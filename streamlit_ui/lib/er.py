"""Build a Graphviz ER diagram (table nodes with columns, keys, crow's-foot edges)."""
from html import escape

BG, HEAD, LINE, DIM = "#0c0c0e", "#26262c", "#3a3a42", "#90909a"
RED, AMBER, FG = "#ef233c", "#f59e0b", "#f4f4f5"
MAX_COLS = 14  # per table in "all" mode


def _markers(col: dict, fk_cols: set[str]) -> tuple[str, str]:
    """Return (text, color) for the PK/FK/PII cell."""
    parts = []
    if col.get("primary_key"):
        parts.append("PK")
    if col["name"] in fk_cols:
        parts.append("FK")
    if col.get("pii"):
        parts.append("PII")
    color = RED if col.get("primary_key") else AMBER
    return " ".join(parts), color


def _visible(t: dict, mode: str, fk_cols: set[str]) -> list[tuple[int, dict]]:
    cols = list(enumerate(t["columns"]))
    if mode == "none":
        return []
    key = [(i, c) for i, c in cols if c.get("primary_key") or c["name"] in fk_cols]
    if mode == "keys":
        return key
    if len(cols) <= MAX_COLS:
        return cols
    keep = {i for i, _ in key}
    for i, _ in cols:
        if len(keep) >= MAX_COLS:
            break
        keep.add(i)
    return [(i, c) for i, c in cols if i in keep]


def _node(idx: int, t: dict, mode: str, focus: str | None) -> str:
    fk_cols = {fk["column"] for fk in t.get("foreign_keys", [])}
    head = RED if t["name"] == focus or focus is None else HEAD
    rows = [f'<TR><TD COLSPAN="3" ALIGN="LEFT" BGCOLOR="{head}"><FONT COLOR="#ffffff" POINT-SIZE="13">'
            f'<B>{escape(t["name"])}</B></FONT></TD></TR>']
    shown = _visible(t, mode, fk_cols)
    for i, c in shown:
        mark, color = _markers(c, fk_cols)
        rows.append(
            f'<TR><TD ALIGN="LEFT"><FONT COLOR="{color}" POINT-SIZE="9"><B>{mark or "&nbsp;"}</B></FONT></TD>'
            f'<TD ALIGN="LEFT" PORT="c{i}"><FONT COLOR="{FG}">{escape(c["name"])}</FONT></TD>'
            f'<TD ALIGN="RIGHT"><FONT COLOR="{DIM}" POINT-SIZE="10">'
            f'{escape(str(c.get("type", ""))[:18])}</FONT></TD></TR>'
        )
    hidden = len(t["columns"]) - len(shown)
    if hidden > 0 and mode != "none":
        rows.append(
            f'<TR><TD COLSPAN="3" ALIGN="LEFT"><FONT COLOR="{DIM}" POINT-SIZE="9">+{hidden} more</FONT></TD></TR>'
        )
    if mode == "none":
        n = t.get("row_count")
        sub = f"{len(t['columns'])} cols" + (f" · {n:,} rows" if n is not None else "")
        rows.append(f'<TR><TD COLSPAN="3" ALIGN="LEFT"><FONT COLOR="{DIM}" POINT-SIZE="10">{sub}</FONT></TD></TR>')
    return (f't{idx} [shape=plain label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="5" '
            f'COLOR="{RED if head == RED and focus else LINE}" BGCOLOR="{BG}">{"".join(rows)}</TABLE>>];')


def neighbours(tables: list[dict], name: str) -> set[str]:
    out = {name}
    for t in tables:
        for fk in t.get("foreign_keys", []):
            if t["name"] == name:
                out.add(fk["ref_table"])
            elif fk["ref_table"] == name:
                out.add(t["name"])
    return out


def build(tables: list[dict], mode: str = "all", focus: str | None = None) -> str:
    """DOT source. mode: all|keys|none columns; focus limits to a table and its FK neighbours."""
    keep = neighbours(tables, focus) if focus else {t["name"] for t in tables}
    sel = [t for t in tables if t["name"] in keep]
    index = {t["name"]: i for i, t in enumerate(sel)}
    colpos = {t["name"]: {c["name"]: i for i, c in enumerate(t["columns"])} for t in sel}
    shown = {t["name"]: {i for i, _ in _visible(t, mode, {fk["column"] for fk in t.get("foreign_keys", [])})}
             for t in sel}
    lines = ['digraph ER {', 'rankdir=LR; bgcolor="transparent"; pad=0.2; nodesep=0.45; ranksep=1.1;',
             'node [fontname="Helvetica"]; edge [fontname="Helvetica"];']
    lines += [_node(index[t["name"]], t, mode, focus) for t in sel]
    for t in sel:
        for fk in t.get("foreign_keys", []):
            if fk["ref_table"] not in index:
                continue
            a, b = index[t["name"]], index[fk["ref_table"]]
            ci, cj = colpos[t["name"]].get(fk["column"]), colpos[fk["ref_table"]].get(fk.get("ref_column") or "")
            src = f"t{a}:c{ci}:e" if ci in shown[t["name"]] else f"t{a}"
            dst = f"t{b}:c{cj}:w" if cj in shown[fk["ref_table"]] else f"t{b}"
            hot = focus in (t["name"], fk["ref_table"])
            lines.append(f'{src} -> {dst} [dir=both arrowtail=crow arrowhead=tee arrowsize=0.9 '
                         f'color="{RED if hot else "#6b6b75"}" penwidth={1.8 if hot else 1.2}];')
    return "\n".join(lines + ["}"])
