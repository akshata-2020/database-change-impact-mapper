
def normalize_name(name: str) -> str:
    """Normalize table and column names for case-insensitive matching."""
    return name.strip().strip('`"[]').lower()


def build_schema_catalog(sql_results: list[dict]) -> dict:
    """
    Build a database schema catalog using CREATE TABLE
    and ALTER TABLE ADD COLUMN statements.
    """

    schema = {}

    for result in sql_results:

        # Read tables created using CREATE TABLE
        for table_info in result.get("create_tables", []):

            table_name = table_info["table"]
            table_key = normalize_name(table_name)

            if table_key not in schema:
                schema[table_key] = {
                    "table": table_name,
                    "columns": {}
                }

            for column in table_info.get("columns", []):

                column_name = column["name"]
                column_key = normalize_name(column_name)

                schema[table_key]["columns"][column_key] = {
                    "name": column_name,
                    "type": column["type"]
                }

        # Include columns added through ALTER TABLE
        for operation in result.get("alter_operations", []):

            if operation.get("operation", "").upper() != "ADD COLUMN":
                continue

            table_name = operation["table"]
            table_key = normalize_name(table_name)

            if table_key not in schema:
                schema[table_key] = {
                    "table": table_name,
                    "columns": {}
                }

            column_name = operation["column"]
            column_key = normalize_name(column_name)

            schema[table_key]["columns"][column_key] = {
                "name": column_name,
                "type": operation["type"]
            }

    return schema


def map_dependencies(
    schema: dict,
    source_dependencies: list[dict]
) -> list[dict]:

    dependency_report = []

    for dependency in source_dependencies:

        table_name = dependency["table"]
        table_key = normalize_name(table_name)

        used_columns = dependency.get("columns", [])

        # Find the referenced table
        if table_key not in schema:

            dependency_report.append({
                "file": dependency["file"],
                "table": table_name,
                "status": "UNKNOWN TABLE",
                "used_columns": used_columns,
                "valid_columns": [],
                "unknown_columns": used_columns
            })

            continue

        table_info = schema[table_key]

        valid_columns = []
        unknown_columns = []

        for column in used_columns:

            # SELECT * means all columns are requested
            if column == "*":
                continue

            column_key = normalize_name(column)

            if column_key in table_info["columns"]:
                valid_columns.append(
                    table_info["columns"][column_key]["name"]
                )
            else:
                unknown_columns.append(column)

        if unknown_columns:
            status = "UNKNOWN COLUMN"
        else:
            status = "MAPPED"

        dependency_report.append({
            "file": dependency["file"],
            "table": table_info["table"],
            "status": status,
            "used_columns": used_columns,
            "valid_columns": valid_columns,
            "unknown_columns": unknown_columns
        })

    return dependency_report


def print_dependency_report(dependency_report: list[dict]) -> None:

    print("\n" + "=" * 65)
    print("SQL-TO-CODE DEPENDENCY MAPPING REPORT")
    print("=" * 65)

    if not dependency_report:
        print("No database dependencies detected.")
        return

    for index, dependency in enumerate(dependency_report, start=1):

        print(f"\nDependency {index}")
        print("-" * 65)

        print(f"Source File : {dependency['file']}")
        print(f"DB Table    : {dependency['table']}")
        print(f"Status      : {dependency['status']}")

        print(
            "Used Columns: "
            + ", ".join(dependency["used_columns"])
        )

        print(
            "Valid Columns: "
            + (
                ", ".join(dependency["valid_columns"])
                if dependency["valid_columns"]
                else "None"
            )
        )

        print(
            "Unknown Columns: "
            + (
                ", ".join(dependency["unknown_columns"])
                if dependency["unknown_columns"]
                else "None"
            )
        )

    print("\n" + "=" * 65)
    print("DEPENDENCY MAPPING COMPLETED")
    print("=" * 65)
