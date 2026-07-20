import time
import uuid
from datetime import datetime, timezone

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.config.settings import get_settings

settings = get_settings()


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        path = request.url.path
        if any(path.startswith(excluded) for excluded in settings.compliance_audit_exclude_paths):
            return await call_next(request)

        correlation_id = request.headers.get("X-Correlation-ID", str(uuid.uuid4()))
        request.state.correlation_id = correlation_id
        start_time = time.time()

        response = await call_next(request)

        duration_ms = int((time.time() - start_time) * 1000)
        response.headers["X-Correlation-ID"] = correlation_id

        if response.status_code >= 400:
            from app.db.session import async_session_factory

            async with async_session_factory() as db:
                from app.db.models.audit import AuditLog

                actor_id = None
                if hasattr(request.state, "user_id"):
                    actor_id = request.state.user_id

                audit_entry = AuditLog(
                    timestamp=datetime.now(timezone.utc),
                    actor_id=actor_id,
                    actor_type="user" if actor_id else "anonymous",
                    actor_ip=request.client.host if request.client else None,
                    actor_user_agent=request.headers.get("user-agent"),
                    action=f"{request.method}:{path}",
                    resource_type=path.split("/")[2] if len(path.split("/")) > 2 else path,
                    details={
                        "method": request.method,
                        "path": path,
                        "query_params": dict(request.query_params),
                        "status_code": response.status_code,
                    },
                    status="error" if response.status_code >= 500 else "warning",
                    severity="error" if response.status_code >= 500 else "warning",
                    correlation_id=correlation_id,
                    request_id=request.state.request_id,
                    duration_ms=duration_ms,
                )
                db.add(audit_entry)
                await db.commit()

        return response
