"""Pydantic schemas for authentication, user profiles, and RBAC."""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class UserRoleOut(BaseModel):
    role_code: str
    role_name: str
    region_id: Optional[UUID] = None
    region_name: Optional[str] = None
    department_id: Optional[UUID] = None
    department_name: Optional[str] = None


class AuthenticatedUserOut(BaseModel):
    id: UUID
    email: str
    full_name: str
    phone: Optional[str] = None
    preferred_language: str = "en"
    is_demo_account: bool = False
    roles: list[UserRoleOut] = Field(default_factory=list)
    role_codes: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    auth_source: str = "supabase"


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=20)
    preferred_language: Optional[str] = Field(default=None, pattern="^(en|ta)$")


class DemoAccountOut(BaseModel):
    email: str
    full_name: str
    role_code: str
    role_label: str
    scope_label: str
    description: str


class DemoTokenRequest(BaseModel):
    """Accepts simulated `.local` demo addresses that RFC EmailStr rejects."""

    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class DemoTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: AuthenticatedUserOut
    warning: str


class DemoAdminInfoOut(BaseModel):
    enabled: bool = True
    email: str
    password: str
    role_code: str = "platform_admin"
    account_type: str = "Demo Administrator"
    warning: str


class DemoAdminLoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(..., min_length=1, max_length=255)


class DemoCitizenInfoOut(BaseModel):
    enabled: bool = True
    email: str
    password: str
    role_code: str = "citizen"
    account_type: str = "Citizen Demo"
    warning: str


class DemoCitizenLoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(..., min_length=1, max_length=255)
