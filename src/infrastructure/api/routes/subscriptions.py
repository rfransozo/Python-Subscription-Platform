from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, Field

from src.application.subscription.commands import (
    CancelSubscriptionCommand,
    CreateSubscriptionCommand,
    UpgradeSubscriptionCommand,
)
from src.application.subscription.handlers import SubscriptionHandler, SubscriptionResponse
from src.application.subscription.queries import (
    GetSubscriptionQuery,
    ListOrganizationSubscriptionsQuery,
)
from src.domain.organization.value_objects import Role
from src.domain.subscription.value_objects import PlanTier, SubscriptionStatus
from src.domain.user.entities import User
from src.infrastructure.api.dependencies import get_subscription_handler
from src.infrastructure.auth.permissions import require_role

router = APIRouter()


class CreateSubscriptionRequest(BaseModel):
    """Request body for creating a subscription."""

    organization_id: UUID
    plan_tier: PlanTier


class CancelSubscriptionRequest(BaseModel):
    """Request body for cancelling a subscription."""

    reason: str = Field(..., min_length=1, max_length=500)


class UpgradeSubscriptionRequest(BaseModel):
    """Request body for upgrading a subscription."""

    new_plan_tier: PlanTier


@router.post(
    "",
    response_model=SubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create subscription",
)
async def create_subscription(
    request: CreateSubscriptionRequest,
    handler: Annotated[SubscriptionHandler, Depends(get_subscription_handler)],
    _: Annotated[User, Depends(require_role(Role.BILLING))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> SubscriptionResponse:
    """Create a new subscription for an organization. Requires Billing role."""
    command = CreateSubscriptionCommand(
        organization_id=request.organization_id,
        plan_tier=request.plan_tier,
        idempotency_key=idempotency_key,
    )
    return await handler.create(command)


@router.get(
    "/organization/{organization_id}",
    response_model=list[SubscriptionResponse],
    summary="List organization subscriptions",
)
async def list_organization_subscriptions(
    organization_id: UUID,
    handler: Annotated[SubscriptionHandler, Depends(get_subscription_handler)],
    _: Annotated[User, Depends(require_role(Role.MEMBER))],
    status_filter: SubscriptionStatus | None = None,
) -> list[SubscriptionResponse]:
    """List all subscriptions for an organization. Requires membership."""
    query = ListOrganizationSubscriptionsQuery(
        organization_id=organization_id,
        status=status_filter,
    )
    return await handler.list_by_organization(query)


@router.get(
    "/{subscription_id}",
    response_model=SubscriptionResponse,
    summary="Get subscription",
)
async def get_subscription(
    subscription_id: UUID,
    handler: Annotated[SubscriptionHandler, Depends(get_subscription_handler)],
) -> SubscriptionResponse:
    """Get subscription details."""
    query = GetSubscriptionQuery(subscription_id=subscription_id)
    return await handler.get(query)


@router.post(
    "/{subscription_id}/cancel",
    response_model=SubscriptionResponse,
    summary="Cancel subscription",
)
async def cancel_subscription(
    subscription_id: UUID,
    request: CancelSubscriptionRequest,
    handler: Annotated[SubscriptionHandler, Depends(get_subscription_handler)],
) -> SubscriptionResponse:
    """Cancel a subscription. Takes effect at end of billing period."""
    command = CancelSubscriptionCommand(
        subscription_id=subscription_id,
        reason=request.reason,
    )
    return await handler.cancel(command)


@router.post(
    "/{subscription_id}/upgrade",
    response_model=SubscriptionResponse,
    summary="Upgrade subscription",
)
async def upgrade_subscription(
    subscription_id: UUID,
    request: UpgradeSubscriptionRequest,
    handler: Annotated[SubscriptionHandler, Depends(get_subscription_handler)],
) -> SubscriptionResponse:
    """Upgrade subscription to a higher tier plan."""
    command = UpgradeSubscriptionCommand(
        subscription_id=subscription_id,
        new_plan_tier=request.new_plan_tier,
    )
    return await handler.upgrade(command)

