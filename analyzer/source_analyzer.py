
import ast
import re
from pathlib import Path


SELECT_PATTERN = re.compile(
    r"\bSELECT\s+(.*?)\s+FROM\s+([A-Za-z_][\w.]*)",
    re.IGNORECASE | re.DOTALL
)


def extract_columns(columns_text: str) -> list[str]:
    columns = []

    for item in columns_text.split(","):
        column = item.strip()

        # Remove SQL aliases.
        column = re.sub(
            r"\s+AS\s+\w+$",
            "",
            column,
            flags=re.IGNORECASE
        )

        # Remove table prefixes such as users.id.
        column = column.split(".")[-1].strip()

        # Remove common SQL identifier quotes.
        column = column.strip('`"[] ')

        if re.fullmatch(r"[A-Za-z_]\w*|\*", column):
            if column not in columns:
                columns.append(column)

    return columns


def extract_queries_from_text(source_text: str) -> list[dict]:
    queries = []

    try:
        syntax_tree = ast.parse(source_text)
    except SyntaxError:
        return queries

    for node in ast.walk(syntax_tree):

        if not isinstance(node, ast.Constant):
            continue

        if not isinstance(node.value, str):
            continue

        text = node.value

        matches = SELECT_PATTERN.finditer(text)

        for match in matches:
            columns_text = match.group(1)
            table_name = match.group(2)

            columns = extract_columns(columns_text)

            queries.append({
                "query_type": "SELECT",
                "table": table_name,
                "columns": columns
            })

    return queries


def analyze_python_file(file_path: Path) -> list[dict]:
    source_text = file_path.read_text(
        encoding="utf-8"
    )

    queries = extract_queries_from_text(source_text)

    results = []

    for query in queries:
        results.append({
            "file": str(file_path),
            "query_type": query["query_type"],
            "table": query["table"],
            "columns": query["columns"]
        })

    return results


def analyze_source_files(files: list[dict]) -> list[dict]:
    dependencies = []

    for file in files:

        if file["type"] not in {"python", "test"}:
            continue

        file_path = file["path"]

        dependencies.extend(
            analyze_python_file(file_path)
        )

    return dependencies
