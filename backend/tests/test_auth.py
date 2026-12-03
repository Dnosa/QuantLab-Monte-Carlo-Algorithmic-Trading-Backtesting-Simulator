"""Tests for authentication and user authorization endpoints."""

import pytest
from httpx import AsyncClient

from app.models.user import User


@pytest.mark.asyncio
async def test_register_new_user_success(client: AsyncClient) -> None:
    """Verify new user registration yields tokens and user profile."""
    payload = {
        "email": "newuser@quantlab.io",
        "password": "SecurePassword123!",
        "display_name": "New Quant",
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201

    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "newuser@quantlab.io"
    assert data["user"]["display_name"] == "New Quant"


@pytest.mark.asyncio
async def test_register_duplicate_email_fails(
    client: AsyncClient, test_user: User
) -> None:
    """Verify registering with an existing email returns 400 Bad Request."""
    payload = {
        "email": test_user.email,
        "password": "AnotherPassword123!",
        "display_name": "Duplicate Trader",
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 400
    assert "already exists" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_login_valid_credentials_success(
    client: AsyncClient, test_user: User
) -> None:
    """Verify login with correct credentials issues access and refresh tokens."""
    payload = {
        "email": test_user.email,
        "password": "StrongSecret123!",
    }
    response = await client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == test_user.email


@pytest.mark.asyncio
async def test_login_wrong_password_fails(
    client: AsyncClient, test_user: User
) -> None:
    """Verify login with incorrect password returns 401 Unauthorized."""
    payload = {
        "email": test_user.email,
        "password": "WrongPassword999!",
    }
    response = await client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 401
    assert "incorrect email or password" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_access_protected_me_with_token(
    client: AsyncClient, auth_headers: dict, test_user: User
) -> None:
    """Verify protected /auth/me returns current user profile when authenticated."""
    response = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200

    data = response.json()
    assert data["email"] == test_user.email
    assert data["display_name"] == test_user.display_name
    assert str(test_user.id) == data["id"]


@pytest.mark.asyncio
async def test_access_protected_me_without_token_fails(
    client: AsyncClient,
) -> None:
    """Verify access without Bearer token returns 401 Unauthorized."""
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token_endpoint(
    client: AsyncClient, test_user: User
) -> None:
    """Verify token refresh endpoint issues new access and refresh tokens."""
    login_payload = {
        "email": test_user.email,
        "password": "StrongSecret123!",
    }
    login_res = await client.post("/api/v1/auth/login", json=login_payload)
    refresh_token = login_res.json()["refresh_token"]

    refresh_res = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh_token}
    )
    assert refresh_res.status_code == 200
    refreshed = refresh_res.json()
    assert "access_token" in refreshed
    assert "refresh_token" in refreshed
