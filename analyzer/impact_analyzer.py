
def normalize_name(name: str) -> str:
    return name.strip().strip('`"[]').lower()


def analyze_change_impact(
    alter_operations: list[dict],
    source_dependencies: list[dict]
) -> list[dict]:

    impact_results = []

    for operation in alter_operations:

        table_name = operation["table"]
        operation_type = operation["operation"].upper()

        impacted_files = []
        impacted_columns = []

        for dependency in source_dependencies:

            # Check whether the source query uses the changed table
            if normalize_name(dependency["table"]) != normalize_name(table_name):
                continue

            used_columns = dependency.get("columns", [])

            # DROP COLUMN
            if operation_type == "DROP COLUMN":

                changed_column = operation["column"]

                if (
                    "*" in used_columns
                    or any(
                        normalize_name(column) == normalize_name(changed_column)
                        for column in used_columns
                    )
                ):
                    impacted_files.append(dependency["file"])
                    impacted_columns.append(changed_column)

            # RENAME COLUMN
            elif operation_type == "RENAME COLUMN":

                old_column = operation["old_column"]

                if (
                    "*" in used_columns
                    or any(
                        normalize_name(column) == normalize_name(old_column)
                        for column in used_columns
                    )
                ):
                    impacted_files.append(dependency["file"])
                    impacted_columns.append(old_column)

        # Remove duplicate file names and columns
        impacted_files = list(dict.fromkeys(impacted_files))
        impacted_columns = list(dict.fromkeys(impacted_columns))

        if operation_type in {"DROP COLUMN", "RENAME COLUMN"}:

            if impacted_files:
                status = "POTENTIAL IMPACT"
            else:
                status = "NO DIRECT DEPENDENCY FOUND"

        elif operation_type == "ADD COLUMN":
            status = "ADDITIVE CHANGE"

        else:
            status = "UNSUPPORTED CHANGE"

        impact_results.append({
            "table": table_name,
            "operation": operation_type,
            "status": status,
            "impacted_files": impacted_files,
            "impacted_columns": impacted_columns
        })

    return impact_results


def print_impact_report(impact_results: list[dict]) -> None:

    print("\n" + "=" * 65)
    print("DATABASE CHANGE IMPACT REPORT")
    print("=" * 65)

    if not impact_results:
        print("No database changes detected.")
        return

    for index, result in enumerate(impact_results, start=1):

        print(f"\nChange {index}")
        print("-" * 65)

        print(f"Table     : {result['table']}")
        print(f"Operation : {result['operation']}")
        print(f"Status    : {result['status']}")

        if result["impacted_files"]:

            print("Potentially affected files:")

            for file in result["impacted_files"]:
                print(f"  - {file}")

            print(
                "Affected columns: "
                + ", ".join(result["impacted_columns"])
            )

        else:
            print("Potentially affected files: None")

    print("\n" + "=" * 65)
    print("CHANGE IMPACT ANALYSIS COMPLETED")
    print("=" * 65)
