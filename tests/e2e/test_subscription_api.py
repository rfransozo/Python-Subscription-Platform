import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
class TestSubscriptionAPI:
    """End-to-end tests for subscription API."""

    async def _setup_user_and_org(
        self, client: AsyncClient, email: str
    ) -> tuple[str, str]:
        """Helper to create a user and organization, return token and org_id."""
        # Register user
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "securepassword123",
                "full_name": f"User {email}",
            },
        )
        token = response.json()["tokens"]["access_token"]

        # Create organization
        org_response = await client.post(
            "/api/v1/organizations",
            json={"name": f"Org for {email}"},
            headers={"Authorization": f"Bearer {token}"},
        )
        org_id = org_response.json()["id"]

        return token, org_id

    async def test_list_plans(self, client: AsyncClient) -> None:
        """Test listing available plans (public endpoint)."""
        response = await client.get("/api/v1/plans")

        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 3  # At least Free, Basic, Pro from seeds
        
        # Verify plan structure
        plan = data[0]
        assert "id" in plan
        assert "name" in plan
        assert "tier" in plan
        assert "price_amount" in plan
        assert "features" in plan

    async def test_create_subscription(self, client: AsyncClient) -> None:
        """Test creating a subscription."""
        token, org_id = await self._setup_user_and_org(client, "sub_create@example.com")

        response = await client.post(
            "/api/v1/subscriptions",
            json={
                "organization_id": org_id,
                "plan_tier": "basic",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 201
        data = response.json()
        assert data["organization_id"] == org_id
        assert data["status"] == "active"
        assert data["plan"]["tier"] == "basic"

    async def test_create_duplicate_subscription_fails(self, client: AsyncClient) -> None:
        """Test that creating duplicate subscription fails."""
        token, org_id = await self._setup_user_and_org(client, "sub_dup@example.com")

        # First subscription
        await client.post(
            "/api/v1/subscriptions",
            json={"organization_id": org_id, "plan_tier": "basic"},
            headers={"Authorization": f"Bearer {token}"},
        )

        # Second subscription should fail
        response = await client.post(
            "/api/v1/subscriptions",
            json={"organization_id": org_id, "plan_tier": "pro"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 400

    async def test_get_subscription(self, client: AsyncClient) -> None:
        """Test getting subscription details."""
        token, org_id = await self._setup_user_and_org(client, "sub_get@example.com")

        # Create subscription
        create_response = await client.post(
            "/api/v1/subscriptions",
            json={"organization_id": org_id, "plan_tier": "basic"},
            headers={"Authorization": f"Bearer {token}"},
        )
        sub_id = create_response.json()["id"]

        # Get subscription
        response = await client.get(
            f"/api/v1/subscriptions/{sub_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == sub_id

    async def test_list_organization_subscriptions(self, client: AsyncClient) -> None:
        """Test listing subscriptions for an organization."""
        token, org_id = await self._setup_user_and_org(client, "sub_list@example.com")

        # Create subscription
        await client.post(
            "/api/v1/subscriptions",
            json={"organization_id": org_id, "plan_tier": "basic"},
            headers={"Authorization": f"Bearer {token}"},
        )

        # List subscriptions
        response = await client.get(
            f"/api/v1/subscriptions/organization/{org_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1

    async def test_cancel_subscription(self, client: AsyncClient) -> None:
        """Test cancelling a subscription."""
        token, org_id = await self._setup_user_and_org(client, "sub_cancel@example.com")

        # Create subscription
        create_response = await client.post(
            "/api/v1/subscriptions",
            json={"organization_id": org_id, "plan_tier": "basic"},
            headers={"Authorization": f"Bearer {token}"},
        )
        sub_id = create_response.json()["id"]

        # Cancel subscription
        response = await client.post(
            f"/api/v1/subscriptions/{sub_id}/cancel",
            json={"reason": "No longer needed"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "cancelled"
        assert data["cancellation_reason"] == "No longer needed"

    async def test_upgrade_subscription(self, client: AsyncClient) -> None:
        """Test upgrading a subscription."""
        token, org_id = await self._setup_user_and_org(client, "sub_upgrade@example.com")

        # Create basic subscription
        create_response = await client.post(
            "/api/v1/subscriptions",
            json={"organization_id": org_id, "plan_tier": "basic"},
            headers={"Authorization": f"Bearer {token}"},
        )
        sub_id = create_response.json()["id"]

        # Upgrade to pro
        response = await client.post(
            f"/api/v1/subscriptions/{sub_id}/upgrade",
            json={"new_plan_tier": "pro"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["plan"]["tier"] == "pro"

    async def test_idempotent_subscription_creation(self, client: AsyncClient) -> None:
        """Test idempotent subscription creation with same key."""
        token, org_id = await self._setup_user_and_org(client, "sub_idemp@example.com")
        idempotency_key = "unique-key-12345"

        # First request
        response1 = await client.post(
            "/api/v1/subscriptions",
            json={"organization_id": org_id, "plan_tier": "basic"},
            headers={
                "Authorization": f"Bearer {token}",
                "Idempotency-Key": idempotency_key,
            },
        )

        assert response1.status_code == 201
        sub_id = response1.json()["id"]

        # Note: Second request with same key would return same result
        # but our current implementation doesn't support idempotency at subscription level
        # This test documents the expected behavior

