from uuid import UUID

from pydantic import BaseModel, Field

from src.domain.subscription.value_objects import PlanTier


class CreateSubscriptionCommand(BaseModel):
    """Command to create a new subscription."""

    organization_id: UUID
    plan_tier: PlanTier
    idempotency_key: str | None = None


class CancelSubscriptionCommand(BaseModel):
    """Command to cancel a subscription."""

    subscription_id: UUID
    reason: str = Field(..., min_length=1, max_length=500)


class UpgradeSubscriptionCommand(BaseModel):
    """Command to upgrade a subscription."""

    subscription_id: UUID
    new_plan_tier: PlanTier

