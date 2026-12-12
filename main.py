# from analyzer.project_scanner import scan_project
# from analyzer.sql_parser import parse_sql_file
# from analyzer.migration_analyzer import build_migration_history


# def main():
#     project_path = "sample_project"

#     files = scan_project(project_path)

#     summary = {}

#     for file in files:
#         file_type = file["type"]
#         summary[file_type] = summary.get(file_type, 0) + 1

#     print()
#     print("=" * 60)
#     print("DATABASE CHANGE IMPACT MAPPER")
#     print("PROJECT ANALYSIS")
#     print("=" * 60)

#     print(f"\nProject: {project_path}")
#     print(f"Total files: {len(files)}")

#     print("\nFILE SUMMARY")
#     print("-" * 60)

#     for file_type, count in sorted(summary.items()):
#         print(f"{file_type.capitalize():18} : {count}")

#     # ---------------------------------------------------------
#     # SQL SCHEMA ANALYSIS
#     # ---------------------------------------------------------

#     print("\nSQL SCHEMA ANALYSIS")
#     print("-" * 60)

#     sql_files = [
#         file for file in files
#         if file["type"] == "sql"
#     ]

#     print(f"SQL files found: {len(sql_files)}")

#     for file in sql_files:
#         result = parse_sql_file(file["path"])

#         print(f"\nFile: {result['file']}")

#         for table in result["create_tables"]:
#             print(f"\n  TABLE: {table['table']}")

#             for column in table["columns"]:
#                 print(
#                     f"    - {column['name']} "
#                     f"({column['type']})"
#                 )

#         for operation in result["alter_operations"]:
#             print("\n  ALTER OPERATION:")
#             print(f"    Table     : {operation['table']}")
#             print(f"    Operation : {operation['operation']}")
#             print(f"    Column    : {operation['column']}")
#             print(f"    Type      : {operation['type']}")

#     # ---------------------------------------------------------
#     # MIGRATION HISTORY
#     # ---------------------------------------------------------

#     print("\nMIGRATION HISTORY")
#     print("-" * 60)

#     migrations = build_migration_history(sql_files)

#     print(f"Total migrations: {len(migrations)}")

#     for migration in migrations:
#         print(
#             f"\n  Version : V{migration['version']}"
#         )

#         print(
#             f"  Name    : {migration['name']}"
#         )

#         print(
#             f"  File    : {migration['file']}"
#         )

#         print(
#             f"  Size    : {migration['size']} bytes"
#         )

#     print("\n" + "=" * 60)
#     print("ANALYSIS COMPLETE")
#     print("=" * 60)


# if __name__ == "__main__":
#     main()


from analyzer.project_scanner import scan_project
from analyzer.sql_parser import parse_sql_file
from analyzer.migration_analyzer import build_migration_history
from analyzer.source_analyzer import analyze_source_files
from analyzer.impact_graph import generate_impact_graph
from analyzer.report_generator import generate_reports
from analyzer.postgres_store import (
    initialize_database,
    save_analysis_to_postgres
)
from analyzer.api_analyzer import (
    analyze_api_dependencies,
    print_api_report
)


def main():

    project_path = "sample_project"

    files = scan_project(project_path)

    # --------------------------------------------------
    # FILE SUMMARY
    # --------------------------------------------------

from collections import Counter

from analyzer.project_scanner import scan_project
from analyzer.sql_parser import parse_sql_file
from analyzer.migration_analyzer import build_migration_history
from analyzer.source_analyzer import analyze_source_files
from analyzer.report_generator import generate_reports



from analyzer.impact_engine import (
    enhance_impact_results,
    print_enhanced_impact_report
)

from analyzer.dependency_mapper import (
    build_schema_catalog,
    map_dependencies,
    print_dependency_report
)

from analyzer.impact_analyzer import (
    analyze_change_impact,
    print_impact_report
)

def main():

    project_path = "sample_project"

    print("\n" + "=" * 65)
    print("DATABASE CHANGE IMPACT MAPPER")
    print("PROJECT ANALYSIS")
    print("=" * 65)

    # PHASE 1: Scan project files
    files = scan_project(project_path)

    print(f"\nProject: {project_path}")
    print(f"Total files: {len(files)}")

    file_summary = Counter(file["type"] for file in files)

    print("\nFILE SUMMARY")
    print("-" * 65)

    for file_type, count in sorted(file_summary.items()):
        print(f"{file_type.capitalize():20}: {count}")

    # PHASE 2: Parse SQL files
    sql_files = [
        file for file in files
        if file["type"] == "sql"
    ]

    sql_results = []

    print("\nSQL SCHEMA ANALYSIS")
    print("-" * 65)

    for file in sql_files:

        result = parse_sql_file(file["path"])
        sql_results.append(result)

        print(f"\nFile: {file['path']}")

        for table in result["create_tables"]:

            print(f"  TABLE: {table['table']}")

            for column in table["columns"]:
                print(
                    f"    - {column['name']} "
                    f"({column['type']})"
                )

        for operation in result["alter_operations"]:
            print("  ALTER OPERATION:")
            print(f"    Table     : {operation['table']}")
            print(f"    Operation : {operation['operation']}")

            if operation["operation"] == "ADD COLUMN":
                print(f"    Column    : {operation['column']}")
                print(f"    Type      : {operation['type']}")

            elif operation["operation"] == "DROP COLUMN":
                print(f"    Column    : {operation['column']}")

            elif operation["operation"] == "RENAME COLUMN":
                print(f"    Old Column: {operation['old_column']}")
                print(f"    New Column: {operation['new_column']}")

    # PHASE 3: Build migration history
    migration_history = build_migration_history(sql_files)

    print("\nMIGRATION HISTORY")
    print("-" * 65)

    for migration in migration_history:

        print(
            f"Version {migration['version']} | "
            f"{migration['name']} | "
            f"{migration['file']}"
        )

    # PHASE 4: Analyze application source code
    source_dependencies = analyze_source_files(files)

    print("\nSOURCE CODE DEPENDENCY ANALYSIS")
    print("-" * 65)

    print(
        f"SQL queries detected: "
        f"{len(source_dependencies)}"
    )

    for dependency in source_dependencies:

        print(f"\nFile  : {dependency['file']}")
        print(f"Table : {dependency['table']}")
        print(
            f"Columns: "
            f"{', '.join(dependency['columns'])}"
        )

    # PHASE 5: Map SQL schema to source code
    schema = build_schema_catalog(sql_results)

    dependency_report = map_dependencies(
        schema,
        source_dependencies
    )

    print_dependency_report(dependency_report)

        # PHASE 6: Analyze database change impact
    all_alter_operations = []

    for result in sql_results:
        all_alter_operations.extend(
            result.get("alter_operations", [])
        )

    impact_results = analyze_change_impact(
        all_alter_operations,
        source_dependencies
    )

    print_impact_report(impact_results)


    # PHASE 7: Generate JSON and HTML reports
    generate_reports(
        project_path,
        files,
        sql_results,
        migration_history,
        source_dependencies,
        dependency_report,
        impact_results
    )
    
    # PHASE 6: API ANALYSIS
    api_results = analyze_api_dependencies(
        files,
        dependency_report
    )

    print_api_report(api_results)

    # PHASE 7: ENHANCED IMPACT ANALYSIS
    enhanced_impact_results = enhance_impact_results(
        impact_results,
        api_results
    )

    print_enhanced_impact_report(
        enhanced_impact_results
    )

    # GENERATE IMPACT REPORT
    report_paths = generate_reports(
        project_path=project_path,
        files=files,
        sql_results=sql_results,
        migration_history=migration_history,
        source_dependencies=source_dependencies,
        dependency_report=dependency_report,
        impact_results=impact_results
)

    # PHASE 8: ENHANCED IMPACT GRAPH
    graph_data, graph_path = generate_impact_graph(
        files,
        dependency_report,
        impact_results,
        api_results,
        enhanced_impact_results
    )

    # POSTGRESQL STORAGE
    initialize_database()

    save_analysis_to_postgres(
        project_path,
        files,
        sql_results,
        migration_history,
        source_dependencies,
        dependency_report,
        impact_results,
        graph_data
    )

     # PHASE 8: Generate visual impact graph
    graph_data, graph_path = generate_impact_graph(
        files,
        dependency_report,
        impact_results
    )
        # PHASE 9: PostgreSQL database integration

    initialize_database()

    save_analysis_to_postgres(
    project_path,
    files,
    sql_results,
    migration_history,
    source_dependencies,
    dependency_report,
    impact_results,
    graph_data,
    api_results,
    enhanced_impact_results
)


    print("\nPROJECT ANALYSIS COMPLETED SUCCESSFULLY.")


if __name__ == "__main__":
    main()


# c:\Users\91942\OneDrive\Documents\resumeproject2026\database-change-impact-mapper\.venv\Scripts\activate.bat
# cd C:\Users\91942\OneDrive\Documents\resumeproject2026\database-change-impact-mapper\frontend
# npm run dev