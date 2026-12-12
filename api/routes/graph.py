
from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row

from api.database import get_db_connection
from api.schemas.impact import GraphResponse


router = APIRouter(tags=["Impact Graph"])


@router.get(
    "/analyses/{analysis_id}/graph",
    response_model=GraphResponse
)
def get_impact_graph(
    analysis_id: int,
    connection=Depends(get_db_connection)
):
    with connection.cursor(row_factory=dict_row) as cursor:

        cursor.execute(
            """
            SELECT
                raw_results->'graph_data'->'nodes' AS nodes
            FROM analysis_runs
            WHERE id = %s
            """,
            (analysis_id,)
        )

        result = cursor.fetchone()

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="Analysis not found"
            )

        nodes = result["nodes"] or []

        cursor.execute(
            """
            SELECT
                source_node_id AS source,
                target_node_id AS target,
                relationship_type AS relationship,
                raw_data
            FROM impact_relationships
            WHERE run_id = %s
            ORDER BY id
            """,
            (analysis_id,)
        )

        edges = cursor.fetchall()

    return {
        "nodes": nodes,
        "edges": edges
    }
