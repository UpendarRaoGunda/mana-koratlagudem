from __future__ import annotations

import re

from pydantic import BaseModel, EmailStr, Field, field_validator


HANDLE_PATTERN = re.compile(r"^[a-z0-9_]{3,24}$")


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=2, max_length=60)
    handle: str = Field(min_length=3, max_length=24)

    @field_validator("handle")
    @classmethod
    def valid_handle(cls, value: str) -> str:
        handle = value.strip().lower().removeprefix("@")
        if not HANDLE_PATTERN.fullmatch(handle):
            raise ValueError("Handle can contain lowercase letters, numbers and underscores only")
        return handle


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=60)
    bio: str | None = Field(default=None, max_length=180)
    location: str | None = Field(default=None, max_length=80)


class CommentCreate(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class MessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class ReportCreate(BaseModel):
    target_type: str = Field(pattern="^(post|comment|user)$")
    target_id: str
    reason: str = Field(min_length=3, max_length=300)

