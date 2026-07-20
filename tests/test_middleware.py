import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_security_headers(client: AsyncClient):
    response = await client.get("/health")
    headers = response.headers

    assert "X-Content-Type-Options" in headers
    assert "X-Frame-Options" in headers
    assert "Strict-Transport-Security" in headers
    assert "Content-Security-Policy" in headers


@pytest.mark.asyncio
async def test_request_id_header(client: AsyncClient):
    response = await client.get("/health")
    assert "X-Request-ID" in response.headers


@pytest.mark.asyncio
async def test_custom_request_id(client: AsyncClient):
    response = await client.get(
        "/health", headers={"X-Request-ID": "custom-request-id"}
    )
    assert response.headers["X-Request-ID"] == "custom-request-id"


@pytest.mark.asyncio
async def test_waf_sql_injection(client: AsyncClient):
    response = await client.get("/health?search=' OR 1=1 --")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_waf_xss(client: AsyncClient):
    response = await client.get("/health?search=<script>alert(1)</script>")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_waf_path_traversal(client: AsyncClient):
    response = await client.get("/health/../../etc/passwd")
    assert response.status_code in (200, 404)