from __future__ import annotations
import secrets
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    encrypt_data,
    hash_password,
)
from app.core.exceptions import AuthenticationError, ConflictError, IntegrationError, NotFoundError
from app.db.models.oauth import SocialAccount
from app.db.models.user import User

settings = get_settings()

SOCIAL_PROVIDERS = {"google", "github"}


def get_social_auth_url(provider: str, redirect_uri: str) -> str:
    import urllib.parse

    if provider == "google":
        params = {
            "client_id": settings.social_google_client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "offline",
            "state": secrets.token_urlsafe(16),
        }
        return f"https://accounts.google.com/o/oauth2/auth?{urllib.parse.urlencode(params)}"
    elif provider == "github":
        params = {
            "client_id": settings.social_github_client_id,
            "redirect_uri": redirect_uri,
            "scope": "user:email",
            "state": secrets.token_urlsafe(16),
        }
        return f"https://github.com/login/oauth/authorize?{urllib.parse.urlencode(params)}"
    raise ValueError(f"Unsupported provider: {provider}")


async def exchange_google_code(code: str, redirect_uri: str | None = None) -> dict:
    async with httpx.AsyncClient() as client:
        data = {
            "code": code,
            "client_id": settings.social_google_client_id,
            "client_secret": settings.social_google_client_secret,
            "grant_type": "authorization_code",
        }
        if redirect_uri:
            data["redirect_uri"] = redirect_uri
        response = await client.post("https://oauth2.googleapis.com/token", data=data)
        if response.status_code != 200:
            raise IntegrationError("Failed to exchange Google authorization code")
        return response.json()


async def exchange_github_code(code: str, redirect_uri: str | None = None) -> dict:
    async with httpx.AsyncClient() as client:
        data = {
            "code": code,
            "client_id": settings.social_github_client_id,
            "client_secret": settings.social_github_client_secret,
        }
        if redirect_uri:
            data["redirect_uri"] = redirect_uri
        headers = {"Accept": "application/json"}
        response = await client.post(
            "https://github.com/login/oauth/access_token",
            data=data,
            headers=headers,
        )
        if response.status_code != 200:
            raise IntegrationError("Failed to exchange GitHub authorization code")
        return response.json()


async def get_google_user_info(access_token: str) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if response.status_code != 200:
            raise IntegrationError("Failed to fetch Google user info")
        return response.json()


async def get_github_user_info(access_token: str) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://api.github.com/user",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            },
        )
        if response.status_code != 200:
            raise IntegrationError("Failed to fetch GitHub user info")
        data = response.json()
        if not data.get("email"):
            email_response = await client.get(
                "https://api.github.com/user/emails",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/json",
                },
            )
            if email_response.status_code == 200:
                emails = email_response.json()
                for email in emails:
                    if email.get("primary") and email.get("verified"):
                        data["email"] = email["email"]
                        break
                if not data.get("email") and emails:
                    data["email"] = emails[0]["email"]
        return data


async def handle_social_callback(
    db: AsyncSession,
    provider: str,
    code: str,
    redirect_uri: str | None = None,
) -> tuple[User, str, str, bool]:
    if provider == "google":
        token_data = await exchange_google_code(code, redirect_uri)
        user_info = await get_google_user_info(token_data["access_token"])
        provider_account_id = user_info["id"]
        email = user_info.get("email", "")
        name = user_info.get("name")
        avatar_url = user_info.get("picture")
        provider_access_token = token_data.get("access_token")
        provider_refresh_token = token_data.get("refresh_token")
        expires_in = token_data.get("expires_in")
    elif provider == "github":
        token_data = await exchange_github_code(code, redirect_uri)
        user_info = await get_github_user_info(token_data["access_token"])
        provider_account_id = str(user_info["id"])
        email = user_info.get("email", "")
        name = user_info.get("name")
        avatar_url = user_info.get("avatar_url")
        provider_access_token = token_data.get("access_token")
        provider_refresh_token = token_data.get("refresh_token")
        expires_in = token_data.get("expires_in")
    else:
        raise ValueError(f"Unsupported provider: {provider}")

    result = await db.execute(
        select(SocialAccount).where(
            SocialAccount.provider == provider,
            SocialAccount.provider_account_id == provider_account_id,
        )
    )
    social_account = result.scalar_one_or_none()
    is_new_user = False

    if social_account:
        user_result = await db.execute(select(User).where(User.id == social_account.user_id))
        user = user_result.scalar_one_or_none()
        if not user:
            raise AuthenticationError("Social account linked to non-existent user")
        social_account.access_token_encrypted = encrypt_data(provider_access_token) if provider_access_token else social_account.access_token_encrypted
        social_account.refresh_token_encrypted = encrypt_data(provider_refresh_token) if provider_refresh_token else social_account.refresh_token_encrypted
        if expires_in:
            social_account.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(expires_in))
    else:
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if not user:
            username = email.split("@")[0] if email else f"user_{provider_account_id[:8]}"
            result = await db.execute(select(User).where(User.username == username))
            if result.scalar_one_or_none():
                username = f"{username}_{provider_account_id[:8]}"

            user = User(
                email=email or f"{provider_account_id}@{provider}.social",
                username=username,
                password_hash=hash_password(secrets.token_urlsafe(32)),
                first_name=(name or provider.capitalize()).split(" ")[0],
                last_name=(name or provider.capitalize()).split(" ")[-1] if name and " " in name else f"({provider})",
                is_active=True,
                is_verified=True,
            )
            db.add(user)
            await db.flush()
            is_new_user = True

        social_account = SocialAccount(
            user_id=user.id,
            provider=provider,
            provider_account_id=provider_account_id,
            email=email,
            name=name,
            avatar_url=avatar_url,
            access_token_encrypted=encrypt_data(provider_access_token) if provider_access_token else None,
            refresh_token_encrypted=encrypt_data(provider_refresh_token) if provider_refresh_token else None,
            token_expires_at=datetime.now(timezone.utc) + timedelta(seconds=int(expires_in)) if expires_in else None,
        )
        db.add(social_account)

    await db.flush()

    jwt_access_token = create_access_token(subject=user.id)
    jwt_refresh_token = create_refresh_token(subject=user.id)

    return user, jwt_access_token, jwt_refresh_token, is_new_user


async def link_social_account(
    db: AsyncSession,
    user_id: str,
    provider: str,
    provider_account_id: str,
    email: str,
    name: str | None = None,
    avatar_url: str | None = None,
    access_token: str | None = None,
    refresh_token: str | None = None,
) -> SocialAccount:
    result = await db.execute(
        select(SocialAccount).where(
            SocialAccount.provider == provider,
            SocialAccount.provider_account_id == provider_account_id,
        )
    )
    if result.scalar_one_or_none():
        raise ConflictError(f"Social account already linked to another user")

    account = SocialAccount(
        user_id=user_id,
        provider=provider,
        provider_account_id=provider_account_id,
        email=email,
        name=name,
        avatar_url=avatar_url,
        access_token_encrypted=encrypt_data(access_token) if access_token else None,
        refresh_token_encrypted=encrypt_data(refresh_token) if refresh_token else None,
    )
    db.add(account)
    await db.flush()
    return account


async def unlink_social_account(db: AsyncSession, user_id: str, provider: str) -> None:
    result = await db.execute(
        select(SocialAccount).where(
            SocialAccount.user_id == user_id,
            SocialAccount.provider == provider,
        )
    )
    account = result.scalar_one_or_none()
    if not account:
        raise NotFoundError(f"Social account not found for provider {provider}")
    await db.delete(account)
    await db.flush()


async def get_social_accounts(db: AsyncSession, user_id: str) -> list[SocialAccount]:
    result = await db.execute(
        select(SocialAccount).where(SocialAccount.user_id == user_id)
    )
    return list(result.scalars().all())
