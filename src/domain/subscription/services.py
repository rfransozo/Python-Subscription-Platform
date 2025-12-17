from src.domain.organization.entities import OrganizationId
from src.domain.shared.exceptions import InvalidOperationError, ValidationError
from src.domain.subscription.entities import Plan, Subscription
from src.domain.subscription.events import SubscriptionCreated, SubscriptionUpgraded
from src.domain.subscription.repository import PlanRepository, SubscriptionRepository
from src.domain.subscription.value_objects import PlanTier


class SubscriptionDomainService:
    """Domain service for subscription-related business logic."""

    def __init__(
        self,
        subscription_repository: SubscriptionRepository,
        plan_repository: PlanRepository,
    ) -> None:
        self._subscription_repo = subscription_repository
        self._plan_repo = plan_repository

    async def create_subscription(
        self,
        organization_id: OrganizationId,
        plan: Plan,
    ) -> tuple[Subscription, SubscriptionCreated]:
        """Create a new subscription for an organization."""
        # Check if organization already has an active subscription
        existing = await self._subscription_repo.get_active_by_organization(organization_id)
        if existing is not None:
            raise InvalidOperationError(
                "Organization already has an active subscription. "
                "Please cancel or upgrade the existing subscription."
            )

        if not plan.is_active:
            raise ValidationError("Cannot subscribe to an inactive plan")

        return Subscription.create(organization_id, plan)

    async def upgrade_subscription(
        self,
        subscription: Subscription,
        new_plan_tier: PlanTier,
    ) -> tuple[Subscription, SubscriptionUpgraded]:
        """Upgrade a subscription to a new plan tier."""
        new_plan = await self._plan_repo.get_by_tier(new_plan_tier)
        if new_plan is None:
            raise ValidationError(f"No plan found for tier {new_plan_tier.value}")

        if not new_plan.is_active:
            raise ValidationError("Cannot upgrade to an inactive plan")

        event = subscription.upgrade(new_plan)
        return subscription, event

    def can_access_feature(self, subscription: Subscription, feature: str) -> bool:
        """Check if the subscription's plan includes a specific feature."""
        return feature in subscription.plan.features

