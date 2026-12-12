
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AnalysisResponse(BaseModel):
    id: int
    project_id: int
    generated_at: datetime | None = None
    summary: dict[str, Any] | None = None

    model_config = ConfigDict(from_attributes=True)


class FileResponse(BaseModel):
    id: int
    run_id: int
    path: str
    file_type: str | None = None
    size_bytes: int | None = None


class DependencyResponse(BaseModel):
    id: int
    run_id: int
    file_id: int | None = None
    database_table_id: int | None = None
    status: str | None = None
    used_columns: list[Any] | None = None
    unknown_columns: list[Any] | None = None
    raw_data: dict[str, Any] | None = None


class ApiEndpointResponse(BaseModel):
    id: int
    run_id: int
    file_id: int | None = None
    http_method: str | None = None
    route_path: str | None = None
    graph_node_id: str | None = None
    severity: str | None = None
    details: dict[str, Any] | None = None
