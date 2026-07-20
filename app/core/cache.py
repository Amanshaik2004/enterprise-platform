import json
import logging
from typing import Any, Callable

from redis.asyncio import Redis as AsyncRedis
from redis import Redis as SyncRedis

from app.config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class CacheService:
    def __init__(self):
        self._async_client: AsyncRedis | None = None
        self._sync_client: SyncRedis | None = None
        self._enabled = settings.cache_enabled

    async def get_async_client(self) -> AsyncRedis:
        if self._async_client is None:
            self._async_client = AsyncRedis.from_url(
                settings.redis_url_str,
                password=settings.redis_password or None,
                socket_timeout=settings.redis_socket_timeout,
                socket_connect_timeout=settings.redis_socket_connect_timeout,
                decode_responses=True,
            )
        return self._async_client

    def get_sync_client(self) -> SyncRedis:
        if self._sync_client is None:
            self._sync_client = SyncRedis.from_url(
                settings.redis_url_str,
                password=settings.redis_password or None,
                socket_timeout=settings.redis_socket_timeout,
                socket_connect_timeout=settings.redis_socket_connect_timeout,
                decode_responses=True,
            )
        return self._sync_client

    def _build_key(self, key: str) -> str:
        return f"{settings.cache_prefix}:{key}"

    async def async_get(self, key: str) -> Any | None:
        if not self._enabled:
            return None
        try:
            client = await self.get_async_client()
            value = await client.get(self._build_key(key))
            return json.loads(value) if value else None
        except Exception as e:
            logger.warning(f"Cache get failed for key {key}: {e}")
            return None

    async def async_set(
        self, key: str, value: Any, ttl: int | None = None
    ) -> bool:
        if not self._enabled:
            return False
        try:
            client = await self.get_async_client()
            ttl = ttl or settings.cache_ttl_default
            return bool(
                await client.setex(
                    self._build_key(key), ttl, json.dumps(value, default=str)
                )
            )
        except Exception as e:
            logger.warning(f"Cache set failed for key {key}: {e}")
            return False

    async def async_delete(self, key: str) -> bool:
        if not self._enabled:
            return False
        try:
            client = await self.get_async_client()
            return bool(await client.delete(self._build_key(key)))
        except Exception as e:
            logger.warning(f"Cache delete failed for key {key}: {e}")
            return False

    async def async_invalidate_pattern(self, pattern: str) -> int:
        if not self._enabled:
            return 0
        try:
            client = await self.get_async_client()
            keys = await client.keys(self._build_key(pattern))
            if keys:
                return await client.delete(*keys)
            return 0
        except Exception as e:
            logger.warning(f"Cache invalidation failed for pattern {pattern}: {e}")
            return 0

    def sync_get(self, key: str) -> Any | None:
        if not self._enabled:
            return None
        try:
            client = self.get_sync_client()
            value = client.get(self._build_key(key))
            return json.loads(value) if value else None
        except Exception as e:
            logger.warning(f"Cache sync get failed for key {key}: {e}")
            return None

    def sync_set(
        self, key: str, value: Any, ttl: int | None = None
    ) -> bool:
        if not self._enabled:
            return False
        try:
            client = self.get_sync_client()
            ttl = ttl or settings.cache_ttl_default
            return bool(
                client.setex(self._build_key(key), ttl, json.dumps(value, default=str))
            )
        except Exception as e:
            logger.warning(f"Cache sync set failed for key {key}: {e}")
            return False

    async def close(self) -> None:
        if self._async_client:
            await self._async_client.close()
            self._async_client = None
        if self._sync_client:
            self._sync_client.close()
            self._sync_client = None


cache_service = CacheService()


def cached(ttl: int | None = None):
    def decorator(func: Callable) -> Callable:
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            if not settings.cache_enabled:
                return await func(*args, **kwargs)

            cache_key_parts = [func.__module__, func.__qualname__]
            cache_key_parts.extend(str(a) for a in args)
            cache_key_parts.extend(f"{k}:{v}" for k, v in sorted(kwargs.items()))
            cache_key = ":".join(cache_key_parts)

            cached_value = await cache_service.async_get(cache_key)
            if cached_value is not None:
                return cached_value

            result = await func(*args, **kwargs)
            await cache_service.async_set(cache_key, result, ttl)
            return result

        return wrapper

    return decorator
