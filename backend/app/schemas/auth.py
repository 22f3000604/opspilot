from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, ConfigDict, HttpUrl, field_validator


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    organization_name: str = Field(min_length=2, max_length=100)
    company_url: HttpUrl | None = None

    @field_validator("company_url")
    @classmethod
    def validate_company_url(cls, url):
        if url and (url.username or url.password or len(str(url)) > 2048):
            raise ValueError("Use a website URL without credentials, up to 2048 characters")
        return url


class UserResponse(BaseModel):
    id: UUID
    organization_id: UUID
    name: str
    email: EmailStr
    role: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
