import json
import logging
import re
from pathlib import Path

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

SQL_INJECTION_PATTERNS = [
    r"(\b(select|insert|update|delete|drop|alter|create|truncate|exec|union|union\s+all)\b)",
    r"([';]{2,})",
    r"(\b(or\s+\d+=\d+|and\s+\d+=\d+)\b)",
    r"(--|\bexec\b|\bxp_\b)",
]

XSS_PATTERNS = [
    r"(<script[^>]*>.*?</script>)",
    r"(javascript:\s*)",
    r"(onerror\s*=)",
    r"(onload\s*=)",
    r"(onclick\s*=)",
    r"(onmouseover\s*=)",
]

PATH_TRAVERSAL_PATTERNS = [
    r"(\.\./|\.\.\\)",
    r"(/etc/passwd)",
    r"(/windows/system32)",
]

WAF_DEFAULT_PATTERNS = {
    "sql_injection": SQL_INJECTION_PATTERNS,
    "xss": XSS_PATTERNS,
    "path_traversal": PATH_TRAVERSAL_PATTERNS,
}


class WAFMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, rules_path: str | None = None):
        super().__init__(app)
        self._custom_rules = []
        if rules_path and Path(rules_path).exists():
            try:
                with open(rules_path) as f:
                    self._custom_rules = json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load WAF rules: {e}")

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if not settings.waf_enabled:
            return await call_next(request)

        if await self._is_attack(request):
            logger.warning(
                f"WAF blocked request: {request.method} {request.url.path} "
                f"from {request.client.host if request.client else 'unknown'}"
            )
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=settings.waf_block_status_code,
                content={
                    "error": {
                        "code": settings.waf_error_code,
                        "message": settings.waf_block_message,
                    }
                },
            )

        return await call_next(request)

    async def _is_attack(self, request: Request) -> bool:
        url_path = request.url.path
        query_params = str(dict(request.query_params))
        headers = dict(request.headers)

        if request.method in ("POST", "PUT", "PATCH"):
            try:
                body = await request.json()
                body_str = json.dumps(body)
            except Exception:
                body_str = ""
        else:
            body_str = ""

        combined = f"{url_path} {query_params} {body_str} {headers}"

        for pattern in SQL_INJECTION_PATTERNS:
            if re.search(pattern, combined, re.IGNORECASE):
                logger.debug(f"SQL injection pattern matched: {pattern}")
                return True

        for pattern in XSS_PATTERNS:
            if re.search(pattern, combined, re.IGNORECASE | re.DOTALL):
                logger.debug(f"XSS pattern matched: {pattern}")
                return True

        for pattern in PATH_TRAVERSAL_PATTERNS:
            if re.search(pattern, combined, re.IGNORECASE):
                logger.debug(f"Path traversal pattern matched: {pattern}")
                return True

        for rule in self._custom_rules:
            pattern = rule.get("pattern")
            if pattern and re.search(pattern, combined, re.IGNORECASE):
                logger.debug(f"Custom WAF rule matched: {rule.get('name')}")
                return True

        return False
