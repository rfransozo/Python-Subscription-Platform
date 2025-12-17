import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
class TestAuthAPI:
    """End-to-end tests for authentication API."""

    async def test_register_user(self, client: AsyncClient) -> None:
        """Test user registration."""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "test@example.com",
                "password": "securepassword123",
                "full_name": "Test User",
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert "user" in data
        assert "tokens" in data
        assert data["user"]["email"] == "test@example.com"
        assert data["tokens"]["token_type"] == "bearer"

    async def test_register_duplicate_email_fails(self, client: AsyncClient) -> None:
        """Test that registering with duplicate email fails."""
        # First registration
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "duplicate@example.com",
                "password": "securepassword123",
                "full_name": "First User",
            },
        )

        # Second registration with same email
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "duplicate@example.com",
                "password": "anotherpassword123",
                "full_name": "Second User",
            },
        )

        assert response.status_code == 409

    async def test_login_success(self, client: AsyncClient) -> None:
        """Test successful login."""
        # Register first
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "login@example.com",
                "password": "securepassword123",
                "full_name": "Login User",
            },
        )

        # Login
        response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": "login@example.com",
                "password": "securepassword123",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    async def test_login_invalid_credentials(self, client: AsyncClient) -> None:
        """Test login with invalid credentials."""
        response = await client.post(
            "/api/v1/auth/login",
            data={
                "username": "nonexistent@example.com",
                "password": "wrongpassword",
            },
        )

        assert response.status_code == 401

    async def test_get_current_user(self, client: AsyncClient) -> None:
        """Test getting current user info."""
        # Register and get token
        register_response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "me@example.com",
                "password": "securepassword123",
                "full_name": "Me User",
            },
        )
        token = register_response.json()["tokens"]["access_token"]

        # Get current user
        response = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "me@example.com"
        assert data["full_name"] == "Me User"

    async def test_get_current_user_without_token(self, client: AsyncClient) -> None:
        """Test that getting current user without token fails."""
        response = await client.get("/api/v1/auth/me")
        assert response.status_code == 401

    async def test_refresh_token(self, client: AsyncClient) -> None:
        """Test refreshing access token."""
        # Register and get tokens
        register_response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "refresh@example.com",
                "password": "securepassword123",
                "full_name": "Refresh User",
            },
        )
        refresh_token = register_response.json()["tokens"]["refresh_token"]

        # Refresh token
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

