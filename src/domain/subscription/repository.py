from abc import ABC, abstractmethod

from src.domain.organization.entities import OrganizationId
from src.domain.subscription.entities import Plan, PlanId, Subscription, SubscriptionId
from src.domain.subscription.value_objects import PlanTier, SubscriptionStatus


class SubscriptionRepository(ABC):
    """Abstract repository for Subscription aggregate."""

    @abstractmethod
    async def get_by_id(self, subscription_id: SubscriptionId) -> Subscription | None:
        """Get subscription by ID."""
        pass

    @abstractmethod
    async def save(self, subscription: Subscription) -> Subscription:
        """Save subscription (create or update)."""
        pass

    @abstractmethod
    async def delete(self, subscription_id: SubscriptionId) -> None:
        """Delete subscription by ID."""
        pass

    @abstractmethod
    async def list_by_organization(
        self,
        organization_id: OrganizationId,
        status: SubscriptionStatus | None = None,
    ) -> list[Subscription]:
        """List subscriptions for an organization."""
        pass

    @abstractmethod
    async def get_active_by_organization(
        self, organization_id: OrganizationId
    ) -> Subscription | None:
        """Get the active subscription for an organization."""
        pass


class PlanRepository(ABC):
    """Abstract repository for Plan entity."""

    @abstractmethod
    async def get_by_id(self, plan_id: PlanId) -> Plan | None:
        """Get plan by ID."""
        pass

    @abstractmethod
    async def save(self, plan: Plan) -> Plan:
        """Save plan (create or update)."""
        pass

    @abstractmethod
    async def list_active(self) -> list[Plan]:
        """List all active plans."""
        pass

    @abstractmethod
    async def get_by_tier(self, tier: PlanTier) -> Plan | None:
        """Get plan by tier."""
        pass

