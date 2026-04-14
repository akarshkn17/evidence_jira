from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ArtifactRecord(BaseModel):
    name: str
    relative_path: str
    content_type: str
    size_bytes: int | None = None
    local_path: str | None = None
    gcs_path: str | None = None


class EvidenceBundle(BaseModel):
    request_id: str
    created_at: datetime
    status: Literal["success", "partial", "failed"]
    gcs_prefix: str | None = None
    local_directory: str
    artifacts: list[ArtifactRecord] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
