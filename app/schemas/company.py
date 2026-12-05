from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, HttpUrl

class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    industry: str | None = Field(default=None, max_length=160)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    website: HttpUrl | None = None

class CompanyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    industry: str | None
    country: str | None
    website: str | None
    profile_status: str
    created_at: datetime
    updated_at: datetime
