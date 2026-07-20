from collections.abc import AsyncGenerator, Generator
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import get_settings

settings = get_settings()

_engine_kwargs = {"echo": settings.db_echo, "hide_parameters": settings.db_hide_parameters}
_is_sqlite = settings.db_engine == "sqlite"

if _is_sqlite:
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    _engine_kwargs["pool_size"] = settings.db_pool_size
    _engine_kwargs["max_overflow"] = settings.db_max_overflow
    _engine_kwargs["pool_pre_ping"] = settings.db_pool_pre_ping

engine = create_async_engine(settings.database_url, **_engine_kwargs)

_sync_kwargs = {"echo": settings.db_echo, "hide_parameters": settings.db_hide_parameters}
if not _is_sqlite:
    _sync_kwargs["pool_size"] = settings.db_pool_size
    _sync_kwargs["max_overflow"] = settings.db_max_overflow
    _sync_kwargs["pool_pre_ping"] = settings.db_pool_pre_ping

sync_engine = create_engine(settings.database_url_sync, **_sync_kwargs)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

sync_session_factory = sessionmaker(
    sync_engine,
    class_=Session,
    expire_on_commit=False,
)


async def get_async_session() -> AsyncGenerator[AsyncSession, Any]:
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def get_sync_session() -> Generator[Session, Any, None]:
    with sync_session_factory() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


@event.listens_for(Session, "before_flush")
def set_updated_at(session: Session, flush_context: Any, instances: Any) -> None:
    now = datetime.now(timezone.utc)
    for obj in session.dirty:
        if hasattr(obj, "updated_at") and session.is_modified(obj, include_collections=False):
            obj.updated_at = now
