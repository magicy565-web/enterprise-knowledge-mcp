from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    filename: str
    content_type: str
    size_bytes: int
    sha256: str
    processing_status: str
    processing_attempts: int
    last_error: str | None
    created_at: datetime
    updated_at: datetime


class ParseArtifactRead(BaseModel):
    id: UUID
    source_id: UUID
    parser_name: str
    parser_version: str | None
    status: str
    page_count: int | None
    processing_time_ms: int | None
    created_at: datetime
    markdown: str | None = None
    document_json: dict | None = None
