from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.db.models.api_key import ApiKey


class ApiKeyService:
    KEY_LENGTH: int = 32

    async def create_key(
        self,
        db: AsyncSession,
        user_id: str,
        name: str,
        scopes: list[str] | None = None,
        expires_at: datetime | None = None,
    ) -> tuple[ApiKey, str]:
        raw_key = secrets.token_urlsafe(self.KEY_LENGTH)
        key_prefix = raw_key[:8]
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()

        api_key = ApiKey(
            user_id=user_id,
            name=name,
            key_prefix=key_prefix,
            key_hash=key_hash,
            scopes=scopes or [],
            expires_at=expires_at,
        )
        db.add(api_key)
        await db.flush()

        return api_key, raw_key

    async def get_keys(
        self,
        db: AsyncSession,
        user_id: str,
    ) -> list[ApiKey]:
        result = await db.execute(
            select(ApiKey)
            .where(ApiKey.user_id == user_id)
            .order_by(ApiKey.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_key(
        self,
        db: AsyncSession,
        key_id: str,
        user_id: str,
    ) -> ApiKey:
        result = await db.execute(
            select(ApiKey).where(
                ApiKey.id == key_id,
                ApiKey.user_id == user_id,
            )
        )
        api_key = result.scalar_one_or_none()
        if not api_key:
            raise NotFoundError("API key not found")
        return api_key

    async def update_key(
        self,
        db: AsyncSession,
        key_id: str,
        user_id: str,
        data: dict,
    ) -> ApiKey:
        api_key = await self.get_key(db, key_id, user_id)

        for field in ("name", "scopes", "is_active"):
            if field in data and data[field] is not None:
                setattr(api_key, field, data[field])

        await db.flush()
        await db.refresh(api_key)
        return api_key

    async def revoke_key(
        self,
        db: AsyncSession,
        key_id: str,
        user_id: str,
    ) -> None:
        api_key = await self.get_key(db, key_id, user_id)
        api_key.is_active = False
        await db.flush()

    async def verify_key(
        self,
        db: AsyncSession,
        raw_key: str,
    ) -> str | None:
        if not raw_key or len(raw_key) < 8:
            return None

        key_prefix = raw_key[:8]
        result = await db.execute(
            select(ApiKey).where(
                ApiKey.key_prefix == key_prefix,
                ApiKey.is_active == True,
            )
        )
        candidates = result.scalars().all()

        provided_hash = hashlib.sha256(raw_key.encode()).hexdigest()

        for api_key in candidates:
            if api_key.key_hash == provided_hash:
                if api_key.expires_at and api_key.expires_at < datetime.now(timezone.utc):
                    api_key.is_active = False
                    await db.flush()
                    return None

                api_key.last_used_at = datetime.now(timezone.utc)
                await db.flush()
                return api_key.user_id

        return None

    async def delete_expired_keys(
        self,
        db: AsyncSession,
    ) -> int:
        now = datetime.now(timezone.utc)
        result = await db.execute(
            select(ApiKey).where(
                ApiKey.expires_at.isnot(None),
                ApiKey.expires_at < now,
            )
        )
        expired = list(result.scalars().all())
        for key in expired:
            await db.delete(key)
        await db.flush()
        return len(expired)


api_key_service = ApiKeyService()
