from __future__ import annotations

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.db.session import async_session_factory
from app.services.api_key_service import api_key_service


class ApiKeyAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.headers.get("authorization"):
            return await call_next(request)

        api_key = request.headers.get("X-API-Key")
        if not api_key:
            return await call_next(request)

        async with async_session_factory() as db:
            user_id = await api_key_service.verify_key(db, api_key)
            if not user_id:
                return Response(
                    status_code=401,
                    content='{"error":{"code":"AUTHENTICATION_ERROR","message":"Invalid or expired API key"}}',
                    media_type="application/json",
                    headers={"WWW-Authenticate": "APIKey"},
                )
            await db.commit()

        request.state.api_key_user_id = user_id
        request.state.auth_type = "api_key"

        return await call_next(request)
