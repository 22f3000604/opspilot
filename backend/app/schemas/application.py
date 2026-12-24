from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, HttpUrl, StringConstraints, field_validator, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    base_url: HttpUrl

    @field_validator("base_url")
    @classmethod
    def validate_url(cls, url):
        if url and (url.username or url.password or url.query or url.fragment or len(str(url)) > 2048):
            raise ValueError("Use a base URL without credentials, query parameters or fragments")
        return url


class ApplicationUpdate(ApplicationCreate):
    name: Name | None = None
    base_url: HttpUrl | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set or any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("Provide at least one field and omit unchanged fields")
        return self


class ApplicationResponse(BaseModel):
    id: UUID
    organization_id: UUID
    name: str
    base_url: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
