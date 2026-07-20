import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from redis import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.config.settings import get_settings
from app.core.cache import cache_service
from app.schemas.common import HealthCheckResponse

router = APIRouter(tags=["Health"])
settings = get_settings()
start_time = time.time()


@router.get(
    "/health",
    response_model=HealthCheckResponse,
    summary="Health check endpoint",
    operation_id="health_check",
)
async def health_check(db: AsyncSession = Depends(get_db)):
    db_status = "healthy"
    redis_status = "healthy"

    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "unhealthy"

    try:
        client = await cache_service.get_async_client()
        await client.ping()
    except Exception:
        redis_status = "unhealthy"

    return HealthCheckResponse(
        status="healthy" if db_status == "healthy" and redis_status == "healthy" else "degraded",
        version=settings.app_version,
        uptime=time.time() - start_time,
        database=db_status,
        redis=redis_status,
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/ready",
    summary="Readiness probe",
    operation_id="readiness_probe",
)
async def readiness_probe():
    return {"status": "ready"}


@router.get(
    "/live",
    summary="Liveness probe",
    operation_id="liveness_probe",
)
async def liveness_probe():
    return {"status": "alive"}
