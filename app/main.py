import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
try:
    from prometheus_fastapi_instrumentator import Instrumentator
except ImportError:
    Instrumentator = None

try:
    from slowapi import _rate_limit_exceeded_handler
    from slowapi.errors import RateLimitExceeded
except ImportError:
    _rate_limit_exceeded_handler = None
    RateLimitExceeded = type("RateLimitExceeded", (Exception,), {})

from app.api.v1 import router as api_v1_router
from app.config.logging import LoggingConfig
from app.config.settings import get_settings
from app.core.exceptions import PlatformException, platform_exception_handler
from app.core.rate_limiter import rate_limiter
from app.middleware.cors import setup_cors_middleware
from app.middleware.request_id import RequestIDMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.middleware.metrics import MetricsMiddleware
from app.middleware.waf import WAFMiddleware
from app.middleware.api_key_auth import ApiKeyAuthMiddleware

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    LoggingConfig.setup()
    logger.info(
        "Starting %s v%s in %s mode",
        settings.app_name,
        settings.app_version,
        settings.app_env,
    )
    from app.core.event_subscribers import register_all_subscribers
    register_all_subscribers()
    logger.info("Event subscribers registered")

    yield

    from app.core.webhook_dispatcher import webhook_dispatcher
    await webhook_dispatcher.close()
    logger.info("Shutting down %s", settings.app_name)
    from app.core.cache import cache_service
    await cache_service.close()
    from app.services.integration_service import integration_service
    await integration_service.close()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Enterprise-grade production platform",
    docs_url=settings.app_docs_url if settings.app_env != "production" else None,
    redoc_url=settings.app_redoc_url if settings.app_env != "production" else None,
    openapi_url=settings.app_openapi_url if settings.app_env != "production" else None,
    lifespan=lifespan,
    contact={
        "name": settings.app_contact_name,
        "email": settings.app_contact_email,
    },
    license_info={
        "name": settings.app_license_name,
    },
)

# Middleware (order matters)
app.add_middleware(RequestIDMiddleware)
app.add_middleware(ApiKeyAuthMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(MetricsMiddleware)
app.add_middleware(WAFMiddleware)
setup_cors_middleware(app)

# Rate Limiter
app.state.limiter = rate_limiter
if _rate_limit_exceeded_handler and RateLimitExceeded:
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Exception Handlers
@app.exception_handler(PlatformException)
async def custom_platform_exception_handler(request: Request, exc: PlatformException):
    return platform_exception_handler(request, exc)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": exc.errors(),
            }
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred",
            }
        },
    )


# Routers
app.include_router(api_v1_router, prefix="/api")

# Health (root level)
from app.api.v1.health import router as health_router
app.include_router(health_router)

# OpenTelemetry
if settings.monitoring_enabled:
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create({"service.name": settings.otel_service_name})
        tracer_provider = TracerProvider(resource=resource)
        span_processor = BatchSpanProcessor(
            OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint)
        )
        tracer_provider.add_span_processor(span_processor)
        trace.set_tracer_provider(tracer_provider)

        FastAPIInstrumentor.instrument_app(app)
        logger.info("OpenTelemetry instrumentation enabled")
    except ImportError:
        logger.warning("OpenTelemetry packages not installed, skipping instrumentation")
    except Exception as e:
        logger.warning(f"Failed to initialize OpenTelemetry: {e}")

# Prometheus
if settings.monitoring_enabled and Instrumentator:
    Instrumentator().instrument(app).expose(app, endpoint=settings.monitoring_metrics_path)


@app.get("/", include_in_schema=False)
async def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
    }
