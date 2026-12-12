
import json
import os

from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb


def get_connection():
    """Connect to the PostgreSQL database."""

    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "impact_mapper"),
        user=os.getenv("DB_USER", "impact_user"),
        password=os.getenv("DB_PASSWORD", "impact_password")
    )


def normalize_path(value):
    return str(value).replace("\\", "/")


def json_value(value):
    """Convert Path objects and other values into JSON-safe data."""

    if isinstance(value, Path):
        return str(value)

    if isinstance(value, dict):
        return {
            str(key): json_value(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]

    return value


def initialize_database():
    """Create all database tables from schema.sql."""

    schema_path = (
        Path(__file__).resolve().parent.parent
        / "database"
        / "schema.sql"
    )

    if not schema_path.exists():
        raise FileNotFoundError(
            f"Database schema not found: {schema_path}"
        )

    schema_sql = schema_path.read_text(encoding="utf-8")

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(schema_sql)

    print("PostgreSQL schema initialized successfully.")


def save_analysis_to_postgres(
    project_path,
    files,
    sql_results,
    migration_history,
    source_dependencies,
    dependency_report,
    impact_results,
    graph_data,
    api_results=None,
    enhanced_impact_results=None
):
    """Persist the current analysis run in PostgreSQL."""

    project_path = Path(project_path)
    normalized_project_path = normalize_path(project_path)

    file_ids = {}
    table_ids = {}

    with get_connection() as connection:

        with connection.cursor() as cursor:

            # 1. Create or find the project
            cursor.execute(
                """
                INSERT INTO projects (name, root_path)
                VALUES (%s, %s)
                ON CONFLICT (root_path)
                DO UPDATE SET name = EXCLUDED.name
                RETURNING id
                """,
                (project_path.name, normalized_project_path)
            )

            project_id = cursor.fetchone()[0]

            # 2. Create an analysis run
            summary = {
                "total_files": len(files),
                "sql_files": len(sql_results),
                "migrations": len(migration_history),
                "detected_queries": len(source_dependencies),
                "mapped_dependencies": len(dependency_report),
                "detected_changes": len(impact_results),
                "detected_apis": len(api_results or []),

                "high_severity_impacts": sum(
                    1 for item in (enhanced_impact_results or [])
                    if item.get("severity") == "HIGH"
                ),

                "medium_severity_impacts": sum(
                    1 for item in (enhanced_impact_results or [])
                    if item.get("severity") == "MEDIUM"
                ),

                "low_severity_impacts": sum(
                    1 for item in (enhanced_impact_results or [])
                    if item.get("severity") == "LOW"
                ),
                "potential_impacts": sum(
                    1 for item in impact_results
                    if item.get("status") == "POTENTIAL IMPACT"
                )
            }

            raw_results = {
                "sql_results": sql_results,
                "migration_history": migration_history,
                "source_dependencies": source_dependencies,
                "dependency_report": dependency_report,
                "impact_results": impact_results,
                "api_results": api_results or [],
                "enhanced_impact_results": enhanced_impact_results or [],
                "graph_data": graph_data
                }
            cursor.execute(
                """
                INSERT INTO analysis_runs
                    (project_id, summary, raw_results)
                VALUES (%s, %s, %s)
                RETURNING id
                """,
                (
                    project_id,
                    Jsonb(summary),
                    Jsonb(json_value(raw_results))
                )
            )

            run_id = cursor.fetchone()[0]

            # 3. Store scanned files
            for file in files:

                file_path = normalize_path(file["path"])

                cursor.execute(
                    """
                    INSERT INTO files
                        (run_id, path, file_type, size_bytes)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        run_id,
                        file_path,
                        file["type"],
                        file["size"]
                    )
                )

                file_ids[file_path] = cursor.fetchone()[0]

            # 4. Store database tables and columns
            for sql_file in sql_results:

                for table in sql_file.get("create_tables", []):

                    table_name = table["table"]

                    cursor.execute(
                        """
                        INSERT INTO database_tables
                            (run_id, table_name)
                        VALUES (%s, %s)
                        ON CONFLICT (run_id, table_name)
                        DO UPDATE SET table_name = EXCLUDED.table_name
                        RETURNING id
                        """,
                        (run_id, table_name)
                    )

                    table_id = cursor.fetchone()[0]
                    table_ids[table_name.lower()] = table_id

                    for column in table.get("columns", []):

                        cursor.execute(
                            """
                            INSERT INTO database_columns
                                (table_id, column_name, data_type)
                            VALUES (%s, %s, %s)
                            ON CONFLICT (table_id, column_name)
                            DO UPDATE SET data_type = EXCLUDED.data_type
                            """,
                            (
                                table_id,
                                column["name"],
                                column.get("type")
                            )
                        )

                # Add columns introduced by ADD COLUMN migrations
                for operation in sql_file.get("alter_operations", []):

                    if operation.get("operation") != "ADD COLUMN":
                        continue

                    table_name = operation["table"]

                    table_id = table_ids.get(table_name.lower())

                    if table_id is None:
                        cursor.execute(
                            """
                            INSERT INTO database_tables
                                (run_id, table_name)
                            VALUES (%s, %s)
                            ON CONFLICT (run_id, table_name)
                            DO UPDATE SET table_name = EXCLUDED.table_name
                            RETURNING id
                            """,
                            (run_id, table_name)
                        )

                        table_id = cursor.fetchone()[0]
                        table_ids[table_name.lower()] = table_id

                    cursor.execute(
                        """
                        INSERT INTO database_columns
                            (table_id, column_name, data_type)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (table_id, column_name)
                        DO UPDATE SET data_type = EXCLUDED.data_type
                        """,
                        (
                            table_id,
                            operation["column"],
                            operation.get("type")
                        )
                    )

            # 5. Store migration history
            for migration in migration_history:

                cursor.execute(
                    """
                    INSERT INTO migrations
                        (run_id, version, migration_name,
                         file_path, file_size)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        run_id,
                        migration.get("version"),
                        migration.get("name"),
                        normalize_path(migration.get("file", "")),
                        migration.get("size")
                    )
                )

            # 6. Store SQL queries detected in source files
            for query in source_dependencies:

                file_id = file_ids.get(
                    normalize_path(query.get("file", ""))
                )

                cursor.execute(
                    """
                    INSERT INTO sql_queries
                        (run_id, file_id, query_type,
                         table_name, columns_used, raw_data)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        run_id,
                        file_id,
                        query.get("query_type"),
                        query.get("table"),
                        Jsonb(query.get("columns", [])),
                        Jsonb(json_value(query))
                    )
                )

            # 7. Store dependency mappings
            for dependency in dependency_report:

                file_id = file_ids.get(
                    normalize_path(dependency.get("file", ""))
                )

                table_id = table_ids.get(
                    dependency.get("table", "").lower()
                )

                cursor.execute(
                    """
                    INSERT INTO dependencies
                        (run_id, file_id, database_table_id,
                         status, used_columns, unknown_columns, raw_data)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        run_id,
                        file_id,
                        table_id,
                        dependency.get("status"),
                        Jsonb(dependency.get("used_columns", [])),
                        Jsonb(dependency.get("unknown_columns", [])),
                        Jsonb(json_value(dependency))
                    )
                )

           
            # 8. Store source symbols from graph nodes
            for node in graph_data.get("nodes", []):

                node_type = node.get("type")
                node_id = node.get("id", "")
                label = node.get("label", "")

                if node_type in {"class", "function"}:

                    matching_file_id = None

                    for file_path, file_id in file_ids.items():

                        if node_id.startswith(
                            f"symbol:{file_path}:"
                        ):
                            matching_file_id = file_id
                            break

                    cursor.execute(
                        """
                        INSERT INTO source_symbols
                            (run_id, file_id, symbol_name,
                             symbol_type, graph_node_id)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (
                            run_id,
                            matching_file_id,
                            label,
                            node_type,
                            node_id
                        )
                    )

            # 9. Store API endpoints with severity and details


            # 9. Store API endpoints with severity and details

            api_severity_map = {}

            for impact in (enhanced_impact_results or []):

                severity = impact.get("severity", "INFO")

                for impacted_api in impact.get("impacted_apis", []):

                    if not isinstance(impacted_api, dict):
                        continue

                    methods = impacted_api.get("method", [])
                    if isinstance(methods, str):
                        methods = [methods]

                    route = impacted_api.get(
                        "path",
                        impacted_api.get("endpoint", "")
                    )

                    if not route:
                        continue

                    for method in methods:
                        api_severity_map[
                            (str(method).upper(), str(route))
                        ] = severity

            for api in (api_results or []):

                methods = api.get("method") or ["GET"]

                if isinstance(methods, str):
                    methods = [methods]

                route = api.get("path", "")

                if not route:
                    continue

                file_path = normalize_path(api.get("file", ""))
                file_id = file_ids.get(file_path)

                for method in methods:

                    method = str(method).upper()

                    graph_node_id = (
                        f"endpoint:{api.get('file')}:{method}:{route}"
                    )

                    severity = api_severity_map.get(
                        (method, route),
                        "INFO"
                    )

                    api_details = {
                        "handler": api.get("handler"),
                        "reachable_files": api.get(
                            "reachable_files", []
                        ),
                        "database_dependencies": api.get(
                            "database_dependencies", []
                        ),
                        "severity": severity
                    }

                    cursor.execute(
                        """
                        INSERT INTO api_endpoints
                            (
                                run_id,
                                file_id,
                                http_method,
                                route_path,
                                graph_node_id,
                                severity,
                                details
                            )
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            run_id,
                            file_id,
                            method,
                            route,
                            graph_node_id,
                            severity,
                            Jsonb(json_value(api_details))
                        )
                    )

            # api_severity_map = {}

            # for impact in (enhanced_impact_results or []):

            #     severity = impact.get("severity", "INFO")

            #     for impacted_api in impact.get("impacted_apis", []):

            #         if isinstance(impacted_api, dict):

            #             method = str(
            #                 impacted_api.get("method", "")
            #             ).upper()

            #             route = impacted_api.get(
            #                 "path",
            #                 impacted_api.get("endpoint", "")
            #             )

            #             if not method and " " in str(route):
            #                 method, route = str(route).split(" ", 1)

            #             if method and route:
            #                 api_severity_map[(method, str(route))] = severity

            #         elif isinstance(impacted_api, str):

            #             parts = impacted_api.split(" ", 1)

            #             if len(parts) == 2:
            #                 api_severity_map[
            #                     (parts[0].upper(), parts[1])
            #                 ] = severity

            # for api in (api_results or []):

            #     method = str(api.get("method", "GET")).upper()
            #     route = api.get("path", "")

            #     if not route:
            #         continue

            #     file_path = normalize_path(api.get("file", ""))
            #     file_id = file_ids.get(file_path)

            #     graph_node_id = (
            #         f"endpoint:{api.get('file')}:{method}:{route}"
            #     )

            #     severity = api_severity_map.get(
            #         (method, route),
            #         "INFO"
            #     )

            #     api_details = {
            #         "handler": api.get("handler"),
            #         "reachable_files": api.get("reachable_files", []),
            #         "database_dependencies": api.get(
            #             "database_dependencies", []
            #         ),
            #         "severity": severity
            #     }

            #     cursor.execute(
            #         """
            #         INSERT INTO api_endpoints
            #             (
            #                 run_id, file_id, http_method,
            #                 route_path, graph_node_id,
            #                 severity, details
            #             )
            #         VALUES (%s, %s, %s, %s, %s, %s, %s)
            #         """,
            #         (
            #             run_id,
            #             file_id,
            #             method,
            #             route,
            #             graph_node_id,
            #             severity,
            #             Jsonb(json_value(api_details))
            #         )
            #     )

            # 10. Store graph relationships


            # 9. Store graph relationships
            for edge in graph_data.get("edges", []):

                cursor.execute(
                    """
                    INSERT INTO impact_relationships
                        (run_id, source_node_id,
                         target_node_id, relationship_type, raw_data)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        run_id,
                        edge["source"],
                        edge["target"],
                        edge.get("relationship"),
                        Jsonb(json_value(edge))
                    )
                )



    print("\n" + "=" * 60)
    print("POSTGRESQL STORAGE")
    print("=" * 60)
    print(f"Project ID       : {project_id}")
    print(f"Analysis Run ID  : {run_id}")
    print("Analysis results saved successfully.")

    return run_id
