
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProjectResponse(BaseModel):
    id: int
    name: str
    root_path: str
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
