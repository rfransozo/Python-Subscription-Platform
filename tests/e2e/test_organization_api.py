import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
class TestOrganizationAPI:
    """End-to-end tests for organization API."""

    async def _create_authenticated_user(
        self, client: AsyncClient, email: str
    ) -> tuple[str, str]:
        """Helper to create a user and return token and user_id."""
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "securepassword123",
                "full_name": f"User {email}",
            },
        )
        data = response.json()
        return data["tokens"]["access_token"], data["user"]["id"]

    async def test_create_organization(self, client: AsyncClient) -> None:
        """Test creating an organization."""
        token, _ = await self._create_authenticated_user(client, "org_creator@example.com")

        response = await client.post(
            "/api/v1/organizations",
            json={"name": "My Organization"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "My Organization"
        assert len(data["members"]) == 1
        assert data["members"][0]["role"] == "owner"

    async def test_list_my_organizations(self, client: AsyncClient) -> None:
        """Test listing user's organizations."""
        token, _ = await self._create_authenticated_user(client, "org_list@example.com")

        # Create two organizations
        await client.post(
            "/api/v1/organizations",
            json={"name": "Org 1"},
            headers={"Authorization": f"Bearer {token}"},
        )
        await client.post(
            "/api/v1/organizations",
            json={"name": "Org 2"},
            headers={"Authorization": f"Bearer {token}"},
        )

        # List organizations
        response = await client.get(
            "/api/v1/organizations",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2

    async def test_get_organization(self, client: AsyncClient) -> None:
        """Test getting organization details."""
        token, _ = await self._create_authenticated_user(client, "org_get@example.com")

        # Create organization
        create_response = await client.post(
            "/api/v1/organizations",
            json={"name": "Get Org"},
            headers={"Authorization": f"Bearer {token}"},
        )
        org_id = create_response.json()["id"]

        # Get organization
        response = await client.get(
            f"/api/v1/organizations/{org_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Get Org"

    async def test_get_organization_not_member(self, client: AsyncClient) -> None:
        """Test that non-members cannot access organization."""
        token1, _ = await self._create_authenticated_user(client, "org_owner@example.com")
        token2, _ = await self._create_authenticated_user(client, "non_member@example.com")

        # Create organization with first user
        create_response = await client.post(
            "/api/v1/organizations",
            json={"name": "Private Org"},
            headers={"Authorization": f"Bearer {token1}"},
        )
        org_id = create_response.json()["id"]

        # Try to access with second user
        response = await client.get(
            f"/api/v1/organizations/{org_id}",
            headers={"Authorization": f"Bearer {token2}"},
        )

        assert response.status_code == 403

    async def test_add_member_to_organization(self, client: AsyncClient) -> None:
        """Test adding a member to organization."""
        token1, _ = await self._create_authenticated_user(client, "admin@example.com")
        _, user2_id = await self._create_authenticated_user(client, "new_member@example.com")

        # Create organization
        create_response = await client.post(
            "/api/v1/organizations",
            json={"name": "Team Org"},
            headers={"Authorization": f"Bearer {token1}"},
        )
        org_id = create_response.json()["id"]

        # Add member
        response = await client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={
                "user_id": user2_id,
                "role": "member",
            },
            headers={"Authorization": f"Bearer {token1}"},
        )

        assert response.status_code == 201
        data = response.json()
        assert len(data["members"]) == 2

    async def test_remove_member_from_organization(self, client: AsyncClient) -> None:
        """Test removing a member from organization."""
        token1, _ = await self._create_authenticated_user(client, "remover@example.com")
        _, user2_id = await self._create_authenticated_user(client, "to_remove@example.com")

        # Create organization and add member
        create_response = await client.post(
            "/api/v1/organizations",
            json={"name": "Remove Test Org"},
            headers={"Authorization": f"Bearer {token1}"},
        )
        org_id = create_response.json()["id"]

        await client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"user_id": user2_id, "role": "member"},
            headers={"Authorization": f"Bearer {token1}"},
        )

        # Remove member
        response = await client.delete(
            f"/api/v1/organizations/{org_id}/members/{user2_id}",
            headers={"Authorization": f"Bearer {token1}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["members"]) == 1

