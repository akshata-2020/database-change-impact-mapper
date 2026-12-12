import re
from pathlib import Path


def extract_create_tables(sql_text: str) -> list[dict]:
    tables = []

    pattern = re.compile(
        r"CREATE\s+TABLE\s+(\w+)\s*\((.*?)\);",
        re.IGNORECASE | re.DOTALL
    )

    matches = pattern.findall(sql_text)

    for table_name, columns_block in matches:
        columns = []

        for line in columns_block.splitlines():
            line = line.strip().rstrip(",")

            if not line:
                continue

            if line.upper().startswith(
                ("PRIMARY KEY", "FOREIGN KEY", "CONSTRAINT", "UNIQUE")
            ):
                continue

            parts = line.split()

            if len(parts) >= 2:
                column_name = parts[0]
                data_type = parts[1]

                columns.append({
                    "name": column_name,
                    "type": data_type
                })

        tables.append({
            "table": table_name,
            "columns": columns
        })

    return tables
    

def extract_alter_operations(sql_text: str) -> list[dict]:
    operations = []

    # ADD COLUMN
    add_pattern = re.compile(
        r"ALTER\s+TABLE\s+(\w+)\s+ADD\s+COLUMN\s+(\w+)\s+([\w()]+)",
        re.IGNORECASE
    )

    for table, column, data_type in add_pattern.findall(sql_text):
        operations.append({
            "table": table,
            "operation": "ADD COLUMN",
            "column": column,
            "type": data_type
        })

    # DROP COLUMN
    drop_pattern = re.compile(
        r"ALTER\s+TABLE\s+(\w+)\s+DROP\s+COLUMN\s+(\w+)",
        re.IGNORECASE
    )

    for table, column in drop_pattern.findall(sql_text):
        operations.append({
            "table": table,
            "operation": "DROP COLUMN",
            "column": column
        })

    # RENAME COLUMN
    rename_pattern = re.compile(
        r"ALTER\s+TABLE\s+(\w+)\s+RENAME\s+COLUMN\s+(\w+)\s+TO\s+(\w+)",
        re.IGNORECASE
    )

    for table, old_column, new_column in rename_pattern.findall(sql_text):
        operations.append({
            "table": table,
            "operation": "RENAME COLUMN",
            "old_column": old_column,
            "new_column": new_column
        })

    return operations


def parse_sql_file(file_path: Path) -> dict:
    sql_text = file_path.read_text(encoding="utf-8")

    return {
        "file": str(file_path),
        "create_tables": extract_create_tables(sql_text),
        "alter_operations": extract_alter_operations(sql_text)
    }


