"""Tests for health check endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint_success(client: AsyncClient) -> None:
    """Verify health endpoint responds with 200 and expected status indicators."""
    response = await client.get("/api/v1/health")
    assert response.status_code == 200

    data = response.json()
    assert "status" in data
    assert data["status"] in ["ok", "degraded"]
    assert "app_name" in data
    assert "database" in data
    assert "redis" in data
    assert "connected" in data["database"]


@pytest.mark.asyncio
async def test_root_redirect_to_health(client: AsyncClient) -> None:
    """Verify root / redirects to /api/v1/health."""
    response = await client.get("/", follow_redirects=False)
    assert response.status_code in [302, 307]
    assert response.headers["location"] == "/api/v1/health"
