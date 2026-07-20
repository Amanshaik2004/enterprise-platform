from __future__ import annotations
from datetime import datetime

from pydantic import BaseModel, Field


class OAuth2ClientCreate(BaseModel):
    client_name: str
    redirect_uris: list[str]
    allowed_grant_types: list[str] = ["authorization_code"]
    scopes: list[str] = ["openid", "profile"]
    is_confidential: bool = True
    logo_url: str | None = None


class OAuth2ClientResponse(BaseModel):
    id: str
    client_id: str
    client_name: str
    redirect_uris: list[str]
    allowed_grant_types: list[str]
    scopes: list[str]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class OAuth2ClientSecretResponse(OAuth2ClientResponse):
    client_secret: str


class AuthorizeRequest(BaseModel):
    response_type: str = "code"
    client_id: str
    redirect_uri: str
    scope: str
    state: str
    code_challenge: str | None = None
    code_challenge_method: str | None = None


class TokenRequest(BaseModel):
    grant_type: str
    code: str | None = None
    redirect_uri: str | None = None
    client_id: str | None = None
    client_secret: str | None = None
    refresh_token: str | None = None
    code_verifier: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_token: str | None = None
    scope: str | None = None


class SocialLoginRequest(BaseModel):
    provider: str
    code: str
    redirect_uri: str | None = None


class SocialLoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    is_new_user: bool


class SocialAccountResponse(BaseModel):
    id: str
    provider: str
    email: str
    name: str | None
    avatar_url: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
