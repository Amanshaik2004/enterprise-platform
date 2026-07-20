from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class MFASecretResponse(BaseModel):
    id: str
    otpauth_url: str
    qr_code: str

    model_config = {"from_attributes": True}


class MFAVerifyRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=10)


class MFAVerifyResponse(BaseModel):
    verified: bool
    backup_codes: list[str]


class MFALoginRequest(BaseModel):
    email: str = Field(..., max_length=255)
    password: str
    mfa_code: str = Field(..., min_length=1, max_length=10)


class MFALoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    requires_mfa: bool = True


class MFABackupCodeResponse(BaseModel):
    codes: list[str]


class MFAStatusResponse(BaseModel):
    enabled: bool
    method: str
    verified_at: datetime | None = None

    model_config = {"from_attributes": True}
