import json
import logging
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config.settings import get_settings
from app.core.exceptions import IntegrationError

logger = logging.getLogger(__name__)
settings = get_settings()


class IntegrationService:
    def __init__(self):
        self._client = httpx.AsyncClient(
            timeout=settings.integration_timeout_seconds,
            follow_redirects=True,
        )

    @retry(
        stop=stop_after_attempt(settings.integration_max_retries),
        wait=wait_exponential(multiplier=settings.integration_retry_backoff),
    )
    async def call_external_api(
        self,
        method: str,
        url: str,
        headers: dict[str, str] | None = None,
        body: dict[str, Any] | None = None,
        auth: tuple[str, str] | None = None,
    ) -> dict[str, Any]:
        try:
            response = await self._client.request(
                method=method.upper(),
                url=url,
                headers=headers,
                json=body,
                auth=auth,
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"Integration HTTP error: {e.response.status_code} - {e.response.text}")
            raise IntegrationError(
                message=f"External API returned {e.response.status_code}",
                details={"status_code": e.response.status_code, "response": e.response.text},
            )
        except httpx.RequestError as e:
            logger.error(f"Integration request failed: {e}")
            raise IntegrationError(
                message=f"Request to {url} failed: {str(e)}",
            )
        except Exception as e:
            logger.error(f"Integration unexpected error: {e}")
            raise IntegrationError(message=str(e))

    async def health_check(self, url: str, expected_status: int = 200) -> bool:
        try:
            response = await self._client.get(url, timeout=settings.integration_health_check_timeout)
            return response.status_code == expected_status
        except Exception:
            return False

    async def close(self) -> None:
        await self._client.aclose()


integration_service = IntegrationService()
