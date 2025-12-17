from uuid import UUID

from pydantic import BaseModel

from src.domain.subscription.value_objects import SubscriptionStatus


class GetSubscriptionQuery(BaseModel):
    """Query to get a subscription by ID."""

    subscription_id: UUID


class ListOrganizationSubscriptionsQuery(BaseModel):
    """Query to list subscriptions for an organization."""

    organization_id: UUID
    status: SubscriptionStatus | None = None


class ListPlansQuery(BaseModel):
    """Query to list available plans."""

    active_only: bool = True

