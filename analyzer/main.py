# from analyzer.project_scanner import scan_project


# def main():
#     project_path = "sample_project"

#     files = scan_project(project_path)

#     print("======================================")
#     print("DATABASE CHANGE IMPACT MAPPER")
#     print("======================================")

#     print(f"\nProject: {project_path}")
#     print(f"Total files found: {len(files)}")

#     print("\nFiles:")
#     for file in files:
#         print(f"  ✓ {file}")


# if __name__ == "__main__":
#     main()


from pathlib import Path

from analyzer.project_scanner import scan_project
from analyzer.sql_parser import parse_sql_file
from analyzer.migration_analyzer import build_migration_history
from analyzer.source_analyzer import analyze_source_files
from analyzer.dependency_mapper import (
    build_schema_catalog,
    map_dependencies,
)
from analyzer.impact_analyzer import analyze_change_impact
from analyzer.api_analyzer import analyze_api_dependencies
from analyzer.impact_engine import enhance_impact_results
from analyzer.impact_graph import generate_impact_graph
from analyzer.postgres_store import (
    save_analysis_to_postgres,
    get_connection,
    normalize_path,
)
from analyzer.report_generator import (
    generate_report_data,
    save_json_report,
    generate_html_report,
)


def analyze_project(project_path: str) -> dict:
    """
    Run the complete project-based database impact analysis.
    """

    project_path = Path(project_path).resolve()

    if not project_path.exists() or not project_path.is_dir():
        raise ValueError("Invalid project directory.")

    print("\nStarting project analysis...")
    print(f"Project: {project_path}")

    # 1. Scan project files
    files = scan_project(str(project_path))

    if not files:
        raise ValueError("The uploaded project contains no files.")

    print(f"Files detected: {len(files)}")

    # 2. Parse SQL files
    sql_files = [
        item for item in files
        if item["type"] == "sql"
    ]

    sql_results = [
        parse_sql_file(item["path"])
        for item in sql_files
    ]

    print(f"SQL files parsed: {len(sql_results)}")

    # 3. Build migration history
    migration_history = build_migration_history(sql_files)

    # 4. Analyze source-code SQL dependencies
    source_dependencies = analyze_source_files(files)

    print(f"Source dependencies: {len(source_dependencies)}")

    # 5. Build schema catalog
    schema = build_schema_catalog(sql_results)

    # 6. Map source dependencies to database schema
    dependency_report = map_dependencies(
        schema,
        source_dependencies
    )

    # 7. Extract all detected migration operations
    alter_operations = []

    for sql_result in sql_results:
        alter_operations.extend(
            sql_result.get("alter_operations", [])
        )

    # 8. Analyze database change impacts
    impact_results = analyze_change_impact(
        alter_operations,
        source_dependencies
    )

    # 9. Detect API endpoints and their database dependencies
    api_results = analyze_api_dependencies(
        files,
        dependency_report
    )

    # 10. Enhance impacts with API and severity information
    enhanced_impact_results = enhance_impact_results(
        impact_results,
        api_results
    )

    # 11. Generate graph data using existing graph engine
    graph_data, graph_html_path = generate_impact_graph(
        files,
        dependency_report,
        impact_results,
        api_results,
        enhanced_impact_results
    )

    # 12. Persist analysis in PostgreSQL
    analysis_id = save_analysis_to_postgres(
        project_path=project_path,
        files=files,
        sql_results=sql_results,
        migration_history=migration_history,
        source_dependencies=source_dependencies,
        dependency_report=dependency_report,
        impact_results=impact_results,
        graph_data=graph_data,
        api_results=api_results,
        enhanced_impact_results=enhanced_impact_results,
    )

    # 13. Get project ID
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id
                FROM projects
                WHERE root_path = %s
                """,
                (normalize_path(project_path),)
            )
            project_row = cursor.fetchone()

    if project_row is None:
        raise RuntimeError("Analysis was saved but project lookup failed.")

    project_id = project_row[0]

    # 14. Generate downloadable JSON and HTML reports
    report_folder = (
        project_path.parent
        / "reports"
        / f"analysis_{analysis_id}"
    )

    report_data = generate_report_data(
        project_path=project_path,
        files=files,
        sql_results=sql_results,
        migration_history=migration_history,
        source_dependencies=source_dependencies,
        dependency_report=dependency_report,
        impact_results=impact_results,
    )

    report_data["api_results"] = api_results
    report_data["enhanced_impact_results"] = enhanced_impact_results
    report_data["graph_data"] = graph_data

    json_report = save_json_report(
        report_data,
        report_folder
    )

    html_report = generate_html_report(
        report_data,
        report_folder
    )

    summary = {
        "total_files": len(files),
        "sql_files": len(sql_results),
        "migrations": len(migration_history),
        "detected_queries": len(source_dependencies),
        "mapped_dependencies": len(dependency_report),
        "detected_changes": len(impact_results),
        "detected_apis": len(api_results),
        "potential_impacts": sum(
            1 for item in impact_results
            if item.get("status") == "POTENTIAL IMPACT"
        ),
        "high_severity_impacts": sum(
            1 for item in enhanced_impact_results
            if item.get("severity") == "HIGH"
        ),
        "medium_severity_impacts": sum(
            1 for item in enhanced_impact_results
            if item.get("severity") == "MEDIUM"
        ),
        "low_severity_impacts": sum(
            1 for item in enhanced_impact_results
            if item.get("severity") == "LOW"
        ),
    }

    return {
        "project_id": project_id,
        "analysis_id": analysis_id,
        "project_name": project_path.name,
        "summary": summary,
        "report_files": {
            "json": str(json_report),
            "html": str(html_report),
            "graph": str(graph_html_path),
        },
    }


def main():
    project_path = "sample_project"

    result = analyze_project(project_path)

    print("\nANALYSIS COMPLETED")
    print("==============================")
    print(f"Project ID  : {result['project_id']}")
    print(f"Analysis ID : {result['analysis_id']}")
    print(f"Summary     : {result['summary']}")


if __name__ == "__main__":
    main()
