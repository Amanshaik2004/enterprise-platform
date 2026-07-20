from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.config.settings import get_settings

settings = get_settings()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        response = await call_next(request)

        if settings.secure_hsts_enabled:
            hsts_value = f"max-age={settings.secure_hsts_max_age}"
            if settings.secure_hsts_include_subdomains:
                hsts_value += "; includeSubDomains"
            response.headers["Strict-Transport-Security"] = hsts_value

        if settings.secure_xss_protection:
            response.headers["X-XSS-Protection"] = settings.secure_xss_protection_value

        if settings.secure_content_type_nosniff:
            response.headers["X-Content-Type-Options"] = settings.secure_content_type_options_value

        if settings.secure_frame_deny:
            response.headers["X-Frame-Options"] = settings.secure_frame_options_value

        response.headers["Content-Security-Policy"] = (
            settings.secure_content_security_policy
        )

        response.headers["Referrer-Policy"] = settings.secure_referrer_policy
        response.headers["Permissions-Policy"] = settings.secure_permissions_policy
        response.headers["Cache-Control"] = settings.secure_cache_control
        response.headers["Pragma"] = settings.secure_pragma

        return response
