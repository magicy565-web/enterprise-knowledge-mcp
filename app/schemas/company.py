from datetime import datetime
from uuid import UUID
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints

RegistrationText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]

class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    industry: str | None = Field(default=None, max_length=160)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    website: HttpUrl | None = None
    product: RegistrationText | None = None
    product_category: RegistrationText | None = None
    application: RegistrationText | None = None
    export_markets: list[RegistrationText] = Field(default_factory=list, max_length=40)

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
