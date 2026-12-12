
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row

from api.database import get_db_connection
from api.schemas.analysis import (
    AnalysisResponse,
    FileResponse,
    DependencyResponse,
    ApiEndpointResponse,
)


router = APIRouter(tags=["Analyses"])


def check_analysis_exists(connection, analysis_id: int):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM analysis_runs
            WHERE id = %s
            """,
            (analysis_id,)
        )

        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found"
            )


@router.get(
    "/projects/{project_id}/analyses",
    response_model=list[AnalysisResponse]
)
def get_project_analyses(
    project_id: int,
    connection=Depends(get_db_connection)
):
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id, project_id, generated_at, summary
            FROM analysis_runs
            WHERE project_id = %s
            ORDER BY generated_at DESC
            """,
            (project_id,)
        )

        analyses = cursor.fetchall()

    return analyses


@router.get(
    "/analyses/{analysis_id}",
    response_model=AnalysisResponse
)
def get_analysis(
    analysis_id: int,
    connection=Depends(get_db_connection)
):
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id, project_id, generated_at, summary
            FROM analysis_runs
            WHERE id = %s
            """,
            (analysis_id,)
        )

        analysis = cursor.fetchone()

    if analysis is None:
        raise HTTPException(
            status_code=404,
            detail="Analysis not found"
        )

    return analysis


@router.get(
    "/analyses/{analysis_id}/files",
    response_model=list[FileResponse]
)
def get_analysis_files(
    analysis_id: int,
    connection=Depends(get_db_connection)
):
    check_analysis_exists(connection, analysis_id)

    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id, run_id, path, file_type, size_bytes
            FROM files
            WHERE run_id = %s
            ORDER BY path
            """,
            (analysis_id,)
        )

        return cursor.fetchall()


@router.get(
    "/analyses/{analysis_id}/dependencies",
    response_model=list[DependencyResponse]
)
def get_analysis_dependencies(
    analysis_id: int,
    connection=Depends(get_db_connection)
):
    check_analysis_exists(connection, analysis_id)

    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT
                id,
                run_id,
                file_id,
                database_table_id,
                status,
                used_columns,
                unknown_columns,
                raw_data
            FROM dependencies
            WHERE run_id = %s
            ORDER BY id
            """,
            (analysis_id,)
        )

        return cursor.fetchall()


@router.get(
    "/analyses/{analysis_id}/apis",
    response_model=list[ApiEndpointResponse]
)
def get_analysis_apis(
    analysis_id: int,
    connection=Depends(get_db_connection)
):
    check_analysis_exists(connection, analysis_id)

    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT
                id,
                run_id,
                file_id,
                http_method,
                route_path,
                graph_node_id,
                severity,
                details
            FROM api_endpoints
            WHERE run_id = %s
            ORDER BY id
            """,
            (analysis_id,)
        )

        return cursor.fetchall()


@router.get("/analyses/{analysis_id}/impacts")
def get_analysis_impacts(
    analysis_id: int,
    connection=Depends(get_db_connection)
):
    check_analysis_exists(connection, analysis_id)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                raw_results->'enhanced_impact_results'
            FROM analysis_runs
            WHERE id = %s
            """,
            (analysis_id,)
        )

        result = cursor.fetchone()

    return result[0] or []
