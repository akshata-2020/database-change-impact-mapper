
from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row

from api.database import get_db_connection
from api.schemas.project import ProjectResponse


router = APIRouter(tags=["Projects"])


@router.get(
    "/projects",
    response_model=list[ProjectResponse]
)
def get_projects(connection=Depends(get_db_connection)):

    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id, name, root_path, created_at
            FROM projects
            ORDER BY created_at DESC
            """
        )

        projects = cursor.fetchall()

    return projects


@router.get(
    "/projects/{project_id}",
    response_model=ProjectResponse
)
def get_project(
    project_id: int,
    connection=Depends(get_db_connection)
):

    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id, name, root_path, created_at
            FROM projects
            WHERE id = %s
            """,
            (project_id,)
        )

        project = cursor.fetchone()

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    return project
