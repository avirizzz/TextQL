from __future__ import annotations

from typing import Literal

from sqlglot import Dialect, exp
from sqlglot.errors import ErrorLevel, OptimizeError
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import Scope, traverse_scope
from sqlglot.schema import MappingSchema

from app.db.models import SqlSafetyError, TableSchema, ValidationResult

_READ = (exp.Select, exp.Union)
_WRITE = (exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Alter, exp.Drop)
_FORBIDDEN = (
    exp.Command, exp.Pragma, exp.Attach, exp.Detach, exp.Transaction, exp.Rollback, exp.Commit,
    exp.Set, exp.Use, exp.Into, exp.Lock, exp.Execute, exp.Grant, exp.Revoke, exp.Directory,
    exp.TemporaryProperty, exp.VirtualProperty, exp.Hint, exp.Parameter, exp.Placeholder,
    exp.SessionParameter, exp.CurrentVersion, exp.Block, exp.Semicolon, exp.Dot, exp.Qualify,
    exp.Operator, exp.TableSample,
)
_FUNCTIONS = frozenset("""
    abs and or collate array_agg avg case cast ceil ceiling char character_length coalesce concat concat_ws count
    cume_dist current_date current_time current_timestamp date date_add date_diff date_part date_sub
    date_trunc datetime day day_of_week dense_rank exists exp extract first_value floor format glob
    greatest group_concat hex if ifnull iif instr json json_array json_array_length json_extract
    json_extract_scalar json_group_array json_group_object json_object json_quote json_type json_valid
    julianday lag last_value lead least left length like ln log log10 log2 lower lpad ltrim max min
    mod month nth_value ntile nullif octet_length percent_rank pi position pow power printf quote
    rand random randomblob rank regexp_like replace right round row_number rpad rtrim safe_divide
    sign sqrt stddev stddev_pop stddev_samp strftime string_agg str_position substr substring sum
    time time_to_str timediff timestamp_trunc total trim try_cast ts_or_ds_to_date ts_or_ds_to_timestamp
    typeof unicode unixepoch upper
    variance var_pop var_samp year zeroblob
""".split())  # noqa: SIM905


def _check_tree(tree: exp.Expr, write: bool) -> None:
    if not isinstance(tree, _READ) and not (write and isinstance(tree, _WRITE)):
        raise SqlSafetyError("Unsupported SQL statement")
    if isinstance(tree, (exp.Create, exp.Drop, exp.Alter)):
        kinds = {"TABLE"} if isinstance(tree, exp.Alter) else {"TABLE", "INDEX", "VIEW"}
        if tree.args.get("kind") not in kinds or tree.args.get("temporary") or tree.args.get("replace"):
            raise SqlSafetyError("Unsupported DDL")
    for node in tree.walk():
        if any("sqlglot.meta" in comment for comment in node.comments or ()):
            raise SqlSafetyError("SQL parser directives are forbidden")
        if isinstance(node, _FORBIDDEN):
            raise SqlSafetyError(f"Forbidden SQL operation: {node.key}")
        drop_column = (isinstance(tree, exp.Alter) and isinstance(node, exp.Drop)
                       and node.parent is tree and node.args.get("kind") == "COLUMN")
        if node is not tree and isinstance(node, (exp.DDL, exp.DML, exp.Drop, exp.Alter)) and not drop_column:
            raise SqlSafetyError("Nested writes are forbidden")
        if isinstance(node, exp.Select) and not node.args.get("from_") and any(
            isinstance(e, exp.Star) for e in node.expressions
        ):
            raise SqlSafetyError("SELECT * requires a source")
        if isinstance(node, exp.Select) and not node.expressions:
            raise SqlSafetyError("Empty projection")
        if isinstance(node, exp.CTE) and not isinstance(node.this, (*_READ, exp.Values)):
            raise SqlSafetyError("Unsupported CTE")
        if isinstance(node, exp.In) and node.args.get("field"):
            raise SqlSafetyError("Expected IN list or subquery")
        if isinstance(node, exp.Func):
            name = node.name if isinstance(node, exp.Anonymous) else node.sql_name()
            if name.lower() not in _FUNCTIONS:
                raise SqlSafetyError("Unsupported SQL function")
        if isinstance(node, exp.DataType) and node.this == exp.DType.USERDEFINED:
            raise SqlSafetyError("User-defined types are forbidden")
        if isinstance(node, exp.Select) and node.args.get("operation_modifiers"):
            raise SqlSafetyError("Unsupported SELECT modifier")
        if isinstance(node, exp.Index) and node.name.lower().startswith("sqlite_"):
            raise SqlSafetyError("System indexes are forbidden")
        if isinstance(node, exp.Table):
            if not isinstance(node.this, exp.Identifier) or node.db or node.catalog:
                raise SqlSafetyError("Expected an unqualified table name")
            if node.name.lower().startswith(("sqlite_", "pragma_")):
                raise SqlSafetyError("System tables are forbidden")
        if isinstance(node, exp.Column) and (node.db or node.catalog):
            raise SqlSafetyError("Qualified database references are forbidden")


def _parse(sql: str, dialect: str, write: bool = False) -> list[exp.Expr]:
    if dialect not in {"sqlite", "postgres", "mysql"} or not sql.strip() or "\x00" in sql:
        raise SqlSafetyError("Invalid SQL or dialect")
    if len(sql.encode()) > 100_000:
        raise SqlSafetyError("SQL is too long")
    if dialect == "mysql" and ("/*!" in sql or "/*M!" in sql):
        raise SqlSafetyError("Executable SQL comments are forbidden")
    parser = Dialect.get_or_raise(dialect)
    statements = [tree for tree in parser.parse(sql, error_level=ErrorLevel.RAISE,
                                               error_message_context=0)
                  if not isinstance(tree, exp.Semicolon)]
    if not 1 <= len(statements) <= (20 if write else 1):
        raise SqlSafetyError("Invalid number of SQL statements")
    result = []
    for tree in statements:
        if tree is None:
            raise SqlSafetyError("Empty statement")
        _check_tree(tree, write)
        result.append(tree)
    return result


def _references(tree: exp.Expr, dialect: str, schema: list[TableSchema],
                allowed: set[str] | None) -> set[str]:
    rules = Dialect.get_or_raise(dialect)

    def schema_name(name: str) -> str:
        return rules.normalize_identifier(exp.to_identifier(name, quoted=True)).name

    checked = normalize_identifiers(tree.copy(), dialect=rules)
    known = {schema_name(s.name): s for s in schema}
    names = set()
    virtual = set()
    for scope in traverse_scope(checked):
        for source, resolved in scope.selected_sources.values():
            if isinstance(source, exp.Table) and isinstance(resolved, Scope) and resolved.is_cte:
                virtual.add(id(source))
    for table in checked.find_all(exp.Table):
        if id(table) in virtual:
            continue
        entry = known.get(table.name)
        if entry is None:
            raise SqlSafetyError(f"Unknown table: {table.name}")
        if allowed is not None and entry.name not in allowed:
            raise SqlSafetyError(f"Table not allowed: {entry.name}")
        names.add(entry.name)
    mapping = {key: {schema_name(c.name): "UNKNOWN" for c in entry.columns}
               for key, entry in known.items() if entry.name in names}
    qualified = qualify(checked, dialect=rules, schema=MappingSchema(mapping, dialect=rules, normalize=False))
    # SQLGlot leaves some unresolved HAVING references unqualified.
    for col in qualified.find_all(exp.Column):
        if not col.table:
            scope_root = col.find_ancestor(exp.Select, exp.Union)
            if scope_root is None or col.name not in scope_root.named_selects:
                raise SqlSafetyError(f"Unknown column: {col.name}")
    for union in qualified.find_all(exp.Union):
        order = union.args.get("order")
        if order and any(c.table or c.name not in union.named_selects for c in order.find_all(exp.Column)):
            raise SqlSafetyError("Unknown UNION ordering column")
        for key in ("limit", "offset"):
            clause = union.args.get(key)
            if clause and clause.find(exp.Column):
                raise SqlSafetyError("Invalid UNION row bound")
    return names


def _limit(tree: exp.Expr, cap: int) -> None:
    limit = tree.args.get("limit")
    if limit is not None:
        value = limit.args.get("expression") or limit.args.get("count")
        options = limit.args.get("limit_options")
        if (isinstance(value, exp.Literal) and value.is_int and 0 <= int(value.this) <= cap
                and not (options and (options.args.get("percent") or options.args.get("with_ties")))):
            return
    tree.limit(cap, copy=False)


def _render(tree: exp.Expr, dialect: str) -> str:
    return tree.sql(dialect=dialect, comments=False, unsupported_level=ErrorLevel.RAISE)


def validate_sql(sql: str, schema: list[TableSchema], dialect: str = "sqlite",
                 allowed_tables: set[str] | None = None, max_rows: int = 1000,
                 mode: Literal["read", "write"] = "read") -> ValidationResult:
    try:
        if mode not in ("read", "write") or type(max_rows) is not int or not 0 < max_rows < 2**63:
            raise SqlSafetyError("Invalid validation options")
        trees = _parse(sql, dialect, mode == "write")
        tables: set[str] = set()
        columns: set[str] = set()
        destructive = False
        rendered = []
        for tree in trees:
            if mode == "read":
                tables.update(_references(tree, dialect, schema, allowed_tables))
            else:
                targets = {t.name for t in tree.find_all(exp.Table)}
                if allowed_tables is not None and not targets <= allowed_tables:
                    raise SqlSafetyError("Table not allowed")
                tables.update(targets)
                destructive |= bool(tree.find(exp.Drop)) or (
                    isinstance(tree, (exp.Update, exp.Delete)) and not tree.args.get("where")
                )
            if isinstance(tree, _READ):
                _limit(tree, max_rows)
            columns.update(c.name for c in tree.find_all(exp.Column) if not c.is_star)
            rendered.append(_render(tree, dialect))
        return ValidationResult(ok=True, statement_kind=mode, normalized_sql="; ".join(rendered),
                                tables=sorted(tables), columns=sorted(columns), destructive=destructive)
    except (SqlSafetyError, OptimizeError) as exc:
        error = str(exc)
    except Exception:  # noqa: BLE001 - fail closed on every parser failure
        error = "Could not safely parse or normalize SQL"
    return ValidationResult(ok=False, errors=[error], statement_kind="write" if mode == "write" else "read")
