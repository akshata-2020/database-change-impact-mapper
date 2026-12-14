# import re
# from pathlib import Path


# def extract_create_tables(sql_text: str) -> list[dict]:
#     tables = []

#     pattern = re.compile(
#         r"CREATE\s+TABLE\s+(\w+)\s*\((.*?)\);",
#         re.IGNORECASE | re.DOTALL
#     )

#     matches = pattern.findall(sql_text)

#     for table_name, columns_block in matches:
#         columns = []

#         for line in columns_block.splitlines():
#             line = line.strip().rstrip(",")

#             if not line:
#                 continue

#             if line.upper().startswith(
#                 ("PRIMARY KEY", "FOREIGN KEY", "CONSTRAINT", "UNIQUE")
#             ):
#                 continue

#             parts = line.split()

#             if len(parts) >= 2:
#                 column_name = parts[0]
#                 data_type = parts[1]

#                 columns.append({
#                     "name": column_name,
#                     "type": data_type
#                 })

#         tables.append({
#             "table": table_name,
#             "columns": columns
#         })

#     return tables
    

# def extract_alter_operations(sql_text: str) -> list[dict]:
#     operations = []

#     # ADD COLUMN
#     add_pattern = re.compile(
#         r"ALTER\s+TABLE\s+(\w+)\s+ADD\s+COLUMN\s+(\w+)\s+([\w()]+)",
#         re.IGNORECASE
#     )

#     for table, column, data_type in add_pattern.findall(sql_text):
#         operations.append({
#             "table": table,
#             "operation": "ADD COLUMN",
#             "column": column,
#             "type": data_type
#         })

#     # DROP COLUMN
#     drop_pattern = re.compile(
#         r"ALTER\s+TABLE\s+(\w+)\s+DROP\s+COLUMN\s+(\w+)",
#         re.IGNORECASE
#     )

#     for table, column in drop_pattern.findall(sql_text):
#         operations.append({
#             "table": table,
#             "operation": "DROP COLUMN",
#             "column": column
#         })

#     # RENAME COLUMN
#     rename_pattern = re.compile(
#         r"ALTER\s+TABLE\s+(\w+)\s+RENAME\s+COLUMN\s+(\w+)\s+TO\s+(\w+)",
#         re.IGNORECASE
#     )

#     for table, old_column, new_column in rename_pattern.findall(sql_text):
#         operations.append({
#             "table": table,
#             "operation": "RENAME COLUMN",
#             "old_column": old_column,
#             "new_column": new_column
#         })

#     return operations


# def parse_sql_file(file_path: Path) -> dict:
#     sql_text = file_path.read_text(encoding="utf-8")

#     return {
#         "file": str(file_path),
#         "create_tables": extract_create_tables(sql_text),
#         "alter_operations": extract_alter_operations(sql_text)
#     }


#claudee 
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

DIALECT = "postgres"


def _table_name(table: exp.Table) -> str:
    """Return the plain table name (ignores schema prefix like public.)."""
    return table.name


def _column_type(column_def: exp.ColumnDef) -> str:
    kind = column_def.args.get("kind")
    return kind.sql(dialect=DIALECT) if kind else ""


def _dropped_names(drop: exp.Drop) -> list[str]:
    """Names of the things removed by a DROP (newer sqlglot keeps them in
    `tables`, older versions keep a single item in `this`)."""
    items = drop.args.get("tables") or [drop.this]
    return [item.name for item in items if item is not None]


def _parse_statements(sql_text: str) -> list:
    """Parse SQL text into statements. Bad SQL is skipped, not fatal."""
    try:
        statements = sqlglot.parse(sql_text, read=DIALECT)
    except ParseError:
        return []
    return [s for s in statements if s is not None]


def extract_create_tables(sql_text: str) -> list[dict]:
    tables = []

    for statement in _parse_statements(sql_text):
        if not isinstance(statement, exp.Create):
            continue
        if (statement.args.get("kind") or "").upper() != "TABLE":
            continue

        schema = statement.this  # exp.Schema: table + column definitions
        if not isinstance(schema, exp.Schema):
            continue

        columns = [
            {"name": col.name, "type": _column_type(col)}
            for col in schema.expressions
            if isinstance(col, exp.ColumnDef)
        ]

        tables.append({
            "table": _table_name(schema.this),
            "columns": columns,
        })

    return tables


def extract_alter_operations(sql_text: str) -> list[dict]:
    operations = []

    for statement in _parse_statements(sql_text):

        # DROP TABLE users;
        if isinstance(statement, exp.Drop):
            if (statement.args.get("kind") or "").upper() == "TABLE":
                for name in _dropped_names(statement):
                    operations.append({
                        "table": name,
                        "operation": "DROP TABLE",
                    })
            continue

        if not isinstance(statement, exp.Alter):
            continue
        if (statement.args.get("kind") or "").upper() != "TABLE":
            continue

        table = _table_name(statement.this)

        for action in statement.args.get("actions", []):

            if isinstance(action, exp.ColumnDef):
                operations.append({
                    "table": table,
                    "operation": "ADD COLUMN",
                    "column": action.name,
                    "type": _column_type(action),
                })

            elif isinstance(action, exp.Drop):
                if (action.args.get("kind") or "").upper() == "COLUMN":
                    for name in _dropped_names(action):
                        operations.append({
                            "table": table,
                            "operation": "DROP COLUMN",
                            "column": name,
                        })

            elif isinstance(action, exp.RenameColumn):
                operations.append({
                    "table": table,
                    "operation": "RENAME COLUMN",
                    "old_column": action.this.name,
                    "new_column": action.args["to"].name,
                })

            elif isinstance(action, exp.AlterRename):
                operations.append({
                    "table": table,
                    "operation": "RENAME TABLE",
                    "new_table": action.this.name,
                })

            elif isinstance(action, exp.AlterColumn):
                dtype = action.args.get("dtype")
                if dtype is not None:
                    operations.append({
                        "table": table,
                        "operation": "ALTER COLUMN TYPE",
                        "column": action.this.name,
                        "type": dtype.sql(dialect=DIALECT),
                    })

    return operations


def parse_sql_file(file_path: Path) -> dict:
    sql_text = Path(file_path).read_text(encoding="utf-8")

    return {
        "file": str(file_path),
        "create_tables": extract_create_tables(sql_text),
        "alter_operations": extract_alter_operations(sql_text),
    }