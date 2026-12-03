from datetime import datetime
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{3,50}$")


class ErrorDetail(BaseModel):
    field: str | None = None
    message: str


class ErrorResponse(BaseModel):
    error: str
    message: str
    details: list[ErrorDetail] | None = None
    status_code: int


class UserRegisterRequest(BaseModel):
    username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        description="Unique username (3-50 chars, letters, numbers, underscores, hyphens)",
        examples=["vignesh_dev"],
    )
    email: EmailStr = Field(
        ...,
        description="Unique email address",
        examples=["vignesh@example.com"],
    )
    full_name: str | None = Field(
        default=None,
        max_length=120,
        description="Optional display name",
        examples=["Vigneshwaran"],
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Password (8-128 characters)",
        examples=["StrongPass123!"],
    )

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        cleaned = value.strip()
        if not USERNAME_PATTERN.match(cleaned):
            raise ValueError(
                "Username must be 3-50 characters and contain only letters, numbers, underscores, or hyphens."
            )
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Password cannot be blank or whitespace only.")
        return value


class UserLoginRequest(BaseModel):
    email: EmailStr = Field(
        ...,
        description="Registered email address",
        examples=["vignesh@example.com"],
    )
    password: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Account password",
        examples=["StrongPass123!"],
    )

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    full_name: str | None = None
    is_active: bool
    created_at: datetime


class UserProfileResponse(UserResponse):
    total_chats: int = 0


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class ChatAskRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Question to submit to the AI assistant",
        examples=["Explain how JWT authentication works in FastAPI."],
    )
    provider: Literal["auto", "openai", "gemini", "free", "mock"] | None = Field(
        default=None,
        description="Optional AI provider override for this request",
    )
    api_key: str | None = Field(
        default=None,
        max_length=300,
        description="Optional OpenAI or Gemini API key override (never persisted)",
    )
    model: str | None = Field(
        default=None,
        max_length=100,
        description="Optional model override for this request",
    )

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty or whitespace only.")
        return cleaned

    @field_validator("api_key", "model")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    question: str
    answer: str
    provider: str
    model_used: str
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    items: list[ChatMessageResponse]
    total: int
    limit: int
    offset: int


class HealthResponse(BaseModel):
    status: str
    database: str
    ai_provider: str
    version: str
    details: dict[str, Any] | None = None
