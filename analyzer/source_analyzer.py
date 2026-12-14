
# import ast
# import re
# from pathlib import Path


# SELECT_PATTERN = re.compile(
#     r"\bSELECT\s+(.*?)\s+FROM\s+([A-Za-z_][\w.]*)",
#     re.IGNORECASE | re.DOTALL
# )


# def extract_columns(columns_text: str) -> list[str]:
#     columns = []

#     for item in columns_text.split(","):
#         column = item.strip()

#         # Remove SQL aliases.
#         column = re.sub(
#             r"\s+AS\s+\w+$",
#             "",
#             column,
#             flags=re.IGNORECASE
#         )

#         # Remove table prefixes such as users.id.
#         column = column.split(".")[-1].strip()

#         # Remove common SQL identifier quotes.
#         column = column.strip('`"[] ')

#         if re.fullmatch(r"[A-Za-z_]\w*|\*", column):
#             if column not in columns:
#                 columns.append(column)

#     return columns


# def extract_queries_from_text(source_text: str) -> list[dict]:
#     queries = []

#     try:
#         syntax_tree = ast.parse(source_text)
#     except SyntaxError:
#         return queries

#     for node in ast.walk(syntax_tree):

#         if not isinstance(node, ast.Constant):
#             continue

#         if not isinstance(node.value, str):
#             continue

#         text = node.value

#         matches = SELECT_PATTERN.finditer(text)

#         for match in matches:
#             columns_text = match.group(1)
#             table_name = match.group(2)

#             columns = extract_columns(columns_text)

#             queries.append({
#                 "query_type": "SELECT",
#                 "table": table_name,
#                 "columns": columns
#             })

#     return queries


# def analyze_python_file(file_path: Path) -> list[dict]:
#     source_text = file_path.read_text(
#         encoding="utf-8"
#     )

#     queries = extract_queries_from_text(source_text)

#     results = []

#     for query in queries:
#         results.append({
#             "file": str(file_path),
#             "query_type": query["query_type"],
#             "table": query["table"],
#             "columns": query["columns"]
#         })

#     return results


# def analyze_source_files(files: list[dict]) -> list[dict]:
#     dependencies = []

#     for file in files:

#         if file["type"] not in {"python", "test"}:
#             continue

#         file_path = file["path"]

#         dependencies.extend(
#             analyze_python_file(file_path)
#         )

#     return dependencies

# claude

import ast
import re
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

DIALECT = "postgres"

# Only strings that START with one of these are treated as SQL.
SQL_START = re.compile(
    r"^\s*(SELECT|INSERT|UPDATE|DELETE|WITH)\b",
    re.IGNORECASE
)

# Driver placeholders (%s, %(name)s, ?, :name) are replaced with NULL
# so that the SQL parser can read the query.
PLACEHOLDER_PATTERNS = [
    re.compile(r"%\(\w+\)s"),        # %(name)s
    re.compile(r"%s"),               # %s
    re.compile(r"\?"),               # ?
    re.compile(r"(?<![:\w]):\w+"),   # :name  (but not ::cast)
    re.compile(r"\$\d+"),            # $1
]

SUPPORTED_QUERIES = {
    exp.Select: "SELECT",
    exp.Insert: "INSERT",
    exp.Update: "UPDATE",
    exp.Delete: "DELETE",
}


def _clean_placeholders(sql: str) -> str:
    for pattern in PLACEHOLDER_PATTERNS:
        sql = pattern.sub("NULL", sql)
    return sql


def _string_value(node: ast.AST) -> str | None:
    """Return the SQL-like text of a string or f-string node."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value

    if isinstance(node, ast.JoinedStr):
        # f"SELECT * FROM users WHERE id = {user_id}"
        parts = []
        for part in node.values:
            if isinstance(part, ast.Constant):
                parts.append(str(part.value))
            else:
                parts.append("NULL")   # the {expression} part
        return "".join(parts)

    return None


def _collect_strings(tree: ast.AST) -> list[str]:
    """All string literals in the file, f-strings included once."""
    skip_ids = set()
    strings = []

    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            # Do not read the pieces of an f-string a second time.
            for child in ast.walk(node):
                if child is not node:
                    skip_ids.add(id(child))

    for node in ast.walk(tree):
        if id(node) in skip_ids:
            continue
        value = _string_value(node)
        if value:
            strings.append(value)

    return strings


def _cte_names(statement: exp.Expression) -> set[str]:
    return {cte.alias_or_name.lower() for cte in statement.find_all(exp.CTE)}


def _alias_map(statement: exp.Expression) -> dict[str, str]:
    """Maps alias/name -> real table name (CTEs are not real tables)."""
    ctes = _cte_names(statement)
    mapping = {}

    for table in statement.find_all(exp.Table):
        if not table.name or table.name.lower() in ctes:
            continue
        mapping[table.alias_or_name.lower()] = table.name
        mapping.setdefault(table.name.lower(), table.name)

    return mapping


def _add(usage: dict, table: str, column: str) -> None:
    columns = usage.setdefault(table, [])
    if column not in columns:
        columns.append(column)


def analyze_statement(statement: exp.Expression) -> list[dict]:
    """Return [{query_type, table, columns}] for one parsed statement."""

    query_type = None
    for expression_type, name in SUPPORTED_QUERIES.items():
        if isinstance(statement, expression_type):
            query_type = name
            break

    if query_type is None:
        return []

    aliases = _alias_map(statement)
    real_tables = list(dict.fromkeys(aliases.values()))

    if not real_tables:
        return []

    usage: dict[str, list[str]] = {table: [] for table in real_tables}

    # INSERT INTO users (name, email) ...  -> columns are identifiers
    if isinstance(statement, exp.Insert):
        target = statement.this
        if isinstance(target, exp.Schema):
            for identifier in target.expressions:
                _add(usage, target.this.name, identifier.name)
        else:
            _add(usage, target.name, "*")   # no column list: positional

    # Every column reference (SELECT list, WHERE, JOIN ON, SET, ...)
    for column in statement.find_all(exp.Column):
        column_name = "*" if isinstance(column.this, exp.Star) else column.name

        if column.table:
            # users.email or u.email -> resolve the alias
            table = aliases.get(column.table.lower())
            if table:
                _add(usage, table, column_name)
        else:
            # Unqualified column: if several tables are used we cannot
            # know which one owns it, so every table is flagged. A false
            # alarm is safer than a missed breaking change.
            for table in real_tables:
                _add(usage, table, column_name)

    # SELECT * / SELECT COUNT(*)
    if any(isinstance(star, exp.Star) and not isinstance(star.parent, exp.Count)
           and not isinstance(star.parent, exp.Column)
           for star in statement.find_all(exp.Star)):
        for table in real_tables:
            _add(usage, table, "*")

    return [
        {"query_type": query_type, "table": table, "columns": columns}
        for table, columns in usage.items()
    ]


def extract_columns(columns_text: str) -> list[str]:
    """Kept for backward compatibility with older code/tests."""
    try:
        select = sqlglot.parse_one(
            f"SELECT {columns_text} FROM t", read=DIALECT
        )
    except SqlglotError:
        return []

    columns = []
    for column in select.find_all(exp.Column):
        name = "*" if isinstance(column.this, exp.Star) else column.name
        if name not in columns:
            columns.append(name)
    return columns


def extract_queries_from_text(source_text: str) -> list[dict]:
    queries = []

    try:
        syntax_tree = ast.parse(source_text)
    except SyntaxError:
        return queries

    for text in _collect_strings(syntax_tree):

        if not SQL_START.match(text):
            continue

        try:
            statements = sqlglot.parse(
                _clean_placeholders(text), read=DIALECT
            )
        except SqlglotError:
            continue   # not valid SQL (or a dialect we cannot read)

        for statement in statements:
            if statement is not None:
                queries.extend(analyze_statement(statement))

    return queries


def analyze_python_file(file_path: Path) -> list[dict]:
    try:
        source_text = Path(file_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []

    return [
        {
            "file": str(file_path),
            "query_type": query["query_type"],
            "table": query["table"],
            "columns": query["columns"],
        }
        for query in extract_queries_from_text(source_text)
    ]


def analyze_source_files(files: list[dict]) -> list[dict]:
    dependencies = []

    for file in files:

        if file["type"] not in {"python", "test"}:
            continue

        dependencies.extend(analyze_python_file(file["path"]))

    return dependencies