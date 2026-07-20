from __future__ import annotations
import hashlib
import base64
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.core.exceptions import AuthenticationError, NotFoundError
from app.core.security import hash_password, verify_password
from app.db.models.oauth import (
    OAuth2Client,
    OAuth2AuthorizationCode,
    OAuth2AccessToken,
    OAuth2RefreshToken,
)

settings = get_settings()


def generate_client_id() -> str:
    return uuid4().hex


def generate_client_secret() -> str:
    return secrets.token_urlsafe(48)


def hash_client_secret(secret: str) -> str:
    return hash_password(secret)


def verify_client_secret(secret: str, hashed: str) -> bool:
    return verify_password(secret, hashed)


async def register_client(
    db: AsyncSession,
    user_id: str,
    client_name: str,
    redirect_uris: list[str],
    allowed_grant_types: list[str] | None = None,
    scopes: list[str] | None = None,
    is_confidential: bool = True,
    logo_url: str | None = None,
) -> tuple[OAuth2Client, str]:
    client_id = generate_client_id()
    client_secret = generate_client_secret()

    client = OAuth2Client(
        user_id=user_id,
        client_id=client_id,
        client_secret_hash=hash_client_secret(client_secret),
        client_name=client_name,
        redirect_uris=redirect_uris,
        allowed_grant_types=allowed_grant_types or ["authorization_code"],
        scopes=scopes or ["openid", "profile"],
        is_confidential=is_confidential,
        logo_url=logo_url,
    )
    db.add(client)
    await db.flush()
    return client, client_secret


async def get_client_by_id(db: AsyncSession, client_id: str) -> OAuth2Client | None:
    result = await db.execute(
        select(OAuth2Client).where(OAuth2Client.client_id == client_id)
    )
    return result.scalar_one_or_none()


async def get_user_clients(db: AsyncSession, user_id: str) -> list[OAuth2Client]:
    result = await db.execute(
        select(OAuth2Client).where(OAuth2Client.user_id == user_id)
    )
    return list(result.scalars().all())


async def authenticate_client(
    db: AsyncSession, client_id: str, client_secret: str
) -> OAuth2Client:
    client = await get_client_by_id(db, client_id)
    if not client or not client.is_active:
        raise AuthenticationError("Invalid client credentials")
    if client.is_confidential and not verify_client_secret(client_secret, client.client_secret_hash):
        raise AuthenticationError("Invalid client credentials")
    return client


def generate_authorization_code() -> str:
    return secrets.token_urlsafe(32)


def verify_pkce(code_verifier: str, code_challenge: str, code_challenge_method: str | None) -> bool:
    if code_challenge_method == "S256":
        digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
        expected = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
        return expected == code_challenge
    elif code_challenge_method == "plain":
        return code_verifier == code_challenge
    return True


async def create_authorization_code(
    db: AsyncSession,
    client: OAuth2Client,
    user_id: str,
    scopes: list[str],
    redirect_uri: str,
    code_challenge: str | None = None,
    code_challenge_method: str | None = None,
) -> str:
    code = generate_authorization_code()
    auth_code = OAuth2AuthorizationCode(
        code=code,
        client_id=client.client_id,
        user_id=user_id,
        scopes=scopes,
        redirect_uri=redirect_uri,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.oauth_code_expire_minutes),
        code_challenge=code_challenge,
        code_challenge_method=code_challenge_method,
    )
    db.add(auth_code)
    await db.flush()
    return code


async def verify_authorization_code(
    db: AsyncSession,
    code: str,
    client_id: str,
    redirect_uri: str,
    code_verifier: str | None = None,
) -> OAuth2AuthorizationCode:
    result = await db.execute(
        select(OAuth2AuthorizationCode).where(
            OAuth2AuthorizationCode.code == code,
            OAuth2AuthorizationCode.client_id == client_id,
            OAuth2AuthorizationCode.used == False,
        )
    )
    auth_code = result.scalar_one_or_none()
    if not auth_code:
        raise AuthenticationError("Invalid authorization code")
    if auth_code.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise AuthenticationError("Authorization code expired")
    if auth_code.redirect_uri != redirect_uri:
        raise AuthenticationError("Redirect URI mismatch")
    if auth_code.code_challenge and not verify_pkce(
        code_verifier or "", auth_code.code_challenge, auth_code.code_challenge_method
    ):
        raise AuthenticationError("PKCE verification failed")
    auth_code.used = True
    await db.flush()
    return auth_code


def generate_opaque_token() -> str:
    return secrets.token_urlsafe(48)


async def issue_oauth_tokens(
    db: AsyncSession,
    client_id: str,
    user_id: str,
    scopes: list[str],
) -> tuple[OAuth2AccessToken, OAuth2RefreshToken]:
    token = generate_opaque_token()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.oauth_token_expire_minutes)

    access_token = OAuth2AccessToken(
        token=token,
        client_id=client_id,
        user_id=user_id,
        scopes=scopes,
        expires_at=expires_at,
    )
    db.add(access_token)
    await db.flush()

    refresh_token_str = generate_opaque_token()
    refresh_expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    refresh_token = OAuth2RefreshToken(
        token=refresh_token_str,
        client_id=client_id,
        user_id=user_id,
        access_token_id=access_token.id,
        expires_at=refresh_expires_at,
    )
    db.add(refresh_token)
    await db.flush()

    return access_token, refresh_token


async def refresh_oauth_tokens(
    db: AsyncSession, refresh_token_str: str, client_id: str
) -> tuple[OAuth2AccessToken, OAuth2RefreshToken]:
    result = await db.execute(
        select(OAuth2RefreshToken).where(
            OAuth2RefreshToken.token == refresh_token_str,
            OAuth2RefreshToken.revoked == False,
        )
    )
    old_refresh = result.scalar_one_or_none()
    if not old_refresh or old_refresh.client_id != client_id:
        raise AuthenticationError("Invalid refresh token")
    if old_refresh.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise AuthenticationError("Refresh token expired")

    old_refresh.revoked = True
    await db.flush()

    result = await db.execute(
        select(OAuth2AccessToken).where(OAuth2AccessToken.id == old_refresh.access_token_id)
    )
    old_access = result.scalar_one_or_none()
    if old_access:
        old_access.revoked = True
        await db.flush()

    return await issue_oauth_tokens(
        db, old_refresh.client_id, old_refresh.user_id, old_access.scopes if old_access else []
    )


async def revoke_token(db: AsyncSession, token: str, token_type_hint: str | None = None) -> None:
    if token_type_hint != "refresh_token":
        result = await db.execute(
            select(OAuth2AccessToken).where(OAuth2AccessToken.token == token)
        )
        access_token = result.scalar_one_or_none()
        if access_token:
            access_token.revoked = True
            await db.flush()
            return

    if token_type_hint != "access_token":
        result = await db.execute(
            select(OAuth2RefreshToken).where(OAuth2RefreshToken.token == token)
        )
        refresh_token = result.scalar_one_or_none()
        if refresh_token:
            refresh_token.revoked = True
            await db.flush()
