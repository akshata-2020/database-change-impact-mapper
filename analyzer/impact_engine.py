from copy import deepcopy


BREAKING_OPERATIONS = {
    "DROP COLUMN",
    "RENAME COLUMN",
    "DROP TABLE",
    "RENAME TABLE",
}


def normalize_name(value):
    return str(value).strip().lower()


def normalize_columns(columns):
    return {
        normalize_name(column)
        for column in (columns or [])
    }


def get_impacted_apis(impact, api_results):
    impacted_apis = []

    changed_table = normalize_name(impact.get("table", ""))
    changed_columns = normalize_columns(
        impact.get("impacted_columns", [])
    )
    impacted_files = {
        str(path).replace("\\", "/").lower()
        for path in impact.get("impacted_files", [])
    }

    for api in api_results:
        for dependency in api.get("database_dependencies", []):
            dependency_table = normalize_name(
                dependency.get("table", "")
            )

            if dependency_table != changed_table:
                continue

            source_file = (
                str(dependency.get("source_file", ""))
                .replace("\\", "/")
                .lower()
            )

            used_columns = normalize_columns(
                dependency.get("used_columns", [])
            )

            # Prefer matching the actual changed columns.
            column_match = bool(
                changed_columns and changed_columns.intersection(used_columns)
            )

            # File matching is a fallback when column details
            # are unavailable in the impact result.
            file_match = bool(
                source_file and source_file in impacted_files
            )

            if column_match or file_match:
                impacted_apis.append({
                    "method": api.get("method", []),
                    "path": api.get("path", ""),
                    "handler": api.get("handler", ""),
                    "source_file": source_file,
                    "table": dependency.get("table", ""),
                    "used_columns": dependency.get("used_columns", []),
                })

    # Avoid duplicate endpoint entries.
    unique_apis = {}
    for api in impacted_apis:
        key = (
            tuple(api["method"]),
            api["path"],
            api["handler"],
        )
        unique_apis[key] = api

    return list(unique_apis.values())


def calculate_severity(impact, impacted_apis):
    operation = normalize_name(
        impact.get("operation", "")
    ).upper()

    has_file_impact = bool(impact.get("impacted_files"))
    has_api_impact = bool(impacted_apis)

    if operation in BREAKING_OPERATIONS and has_api_impact:
        return "HIGH"

    if operation in BREAKING_OPERATIONS and has_file_impact:
        return "HIGH"

    if has_api_impact:
        return "MEDIUM"

    if has_file_impact:
        return "MEDIUM"

    if "ADD COLUMN" in operation or "ADDITIVE" in operation:
        return "LOW"

    return "INFO"


def enhance_impact_results(impact_results, api_results):
    enhanced_results = deepcopy(impact_results)

    for impact in enhanced_results:
        impacted_apis = get_impacted_apis(
            impact,
            api_results
        )

        impact["impacted_apis"] = impacted_apis
        impact["api_impact_count"] = len(impacted_apis)
        impact["severity"] = calculate_severity(
            impact,
            impacted_apis
        )

    return enhanced_results


def print_enhanced_impact_report(impact_results):
    print("\n" + "=" * 70)
    print("ENHANCED CHANGE IMPACT REPORT")
    print("=" * 70)

    if not impact_results:
        print("No database changes available for impact analysis.")
        return

    for index, impact in enumerate(impact_results, start=1):
        print(f"\nChange {index}")
        print("-" * 70)

        print("Table       :", impact.get("table", "Unknown"))
        print("Operation   :", impact.get("operation", "Unknown"))
        print("Status      :", impact.get("status", "Unknown"))
        print("Severity    :", impact.get("severity", "INFO"))

        print("\nImpacted Files:")
        files = impact.get("impacted_files", [])

        if files:
            for file in files:
                print("  -", file)
        else:
            print("  None detected.")

        print("\nPotentially Impacted APIs:")
        apis = impact.get("impacted_apis", [])

        if apis:
            for api in apis:
                methods = ", ".join(api.get("method", []))
                print(
                    f"  - {methods} {api.get('path', '')}"
                )
                print(
                    f"    Handler: {api.get('handler', '')}"
                )
        else:
            print("  None detected.")

        print(
            "\nAPI Impact Count:",
            impact.get("api_impact_count", 0)
        )

    print("\n" + "=" * 70)
    print("ENHANCED IMPACT ANALYSIS COMPLETED")
    print("=" * 70)