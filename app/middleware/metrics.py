import time

from fastapi import Request, Response
from prometheus_client import Counter, Histogram, Gauge
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.config.settings import get_settings

settings = get_settings()

http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status_code"],
)

http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)

active_requests = Gauge(
    "http_active_requests",
    "Active HTTP requests",
    ["method"],
)

http_request_size_bytes = Histogram(
    "http_request_size_bytes",
    "HTTP request size in bytes",
    ["method"],
    buckets=(256, 1024, 4096, 16384, 65536, 262144, 1048576),
)

http_response_size_bytes = Histogram(
    "http_response_size_bytes",
    "HTTP response size in bytes",
    ["method", "path"],
    buckets=(256, 1024, 4096, 16384, 65536, 262144, 1048576),
)


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if not settings.monitoring_enabled:
            return await call_next(request)

        method = request.method
        path = request.url.path

        active_requests.labels(method=method).inc()
        start_time = time.time()

        response = await call_next(request)

        duration = time.time() - start_time
        status_code = response.status_code

        http_requests_total.labels(
            method=method, path=path, status_code=status_code
        ).inc()

        http_request_duration_seconds.labels(
            method=method, path=path
        ).observe(duration)

        active_requests.labels(method=method).dec()

        if request.scope.get("content_length"):
            http_request_size_bytes.labels(method=method).observe(
                request.scope["content_length"]
            )

        content_length = response.headers.get("content-length")
        if content_length:
            http_response_size_bytes.labels(method=method, path=path).observe(
                int(content_length)
            )

        return response
