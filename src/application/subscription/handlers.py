from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from src.application.shared.exceptions import NotFoundError, ValidationError
from src.application.subscription.commands import (
    CancelSubscriptionCommand,
    CreateSubscriptionCommand,
    UpgradeSubscriptionCommand,
)
from src.application.subscription.queries import (
    GetSubscriptionQuery,
    ListOrganizationSubscriptionsQuery,
    ListPlansQuery,
)
from src.domain.organization.entities import OrganizationId
from src.domain.shared.exceptions import InvalidOperationError
from src.domain.subscription.entities import Subscription, SubscriptionId
from src.domain.subscription.services import SubscriptionDomainService
from src.infrastructure.persistence.unit_of_work import SQLAlchemyUnitOfWork


class PlanResponse(BaseModel):
    """Response for subscription plan."""

    id: str
    name: str
    tier: str
    price_amount: Decimal
    price_currency: str
    billing_cycle: str
    features: list[str]
    is_active: bool


class SubscriptionResponse(BaseModel):
    """Response for subscription."""

    id: str
    organization_id: str
    plan: PlanResponse
    status: str
    current_period_start: datetime
    current_period_end: datetime
    cancelled_at: datetime | None
    cancellation_reason: str | None
    created_at: datetime
    updated_at: datetime


class SubscriptionHandler:
    """Handler for subscription use cases."""

    def __init__(self, uow: SQLAlchemyUnitOfWork) -> None:
        self._uow = uow
        self._domain_service = SubscriptionDomainService(
            subscription_repository=uow.subscriptions,
            plan_repository=uow.plans,
        )

    def _plan_to_response(self, plan) -> PlanResponse:  # type: ignore
        """Convert plan entity to response."""
        return PlanResponse(
            id=str(plan.id.value),
            name=plan.name,
            tier=plan.tier.value,
            price_amount=plan.price.amount,
            price_currency=plan.price.currency,
            billing_cycle=plan.billing_cycle.value,
            features=plan.features,
            is_active=plan.is_active,
        )

    def _to_response(self, subscription: Subscription) -> SubscriptionResponse:
        """Convert subscription entity to response."""
        return SubscriptionResponse(
            id=str(subscription.id.value),
            organization_id=str(subscription.organization_id.value),
            plan=self._plan_to_response(subscription.plan),
            status=subscription.status.value,
            current_period_start=subscription.current_period_start,
            current_period_end=subscription.current_period_end,
            cancelled_at=subscription.cancelled_at,
            cancellation_reason=subscription.cancellation_reason,
            created_at=subscription.created_at,
            updated_at=subscription.updated_at,
        )

    async def create(self, command: CreateSubscriptionCommand) -> SubscriptionResponse:
        """Create a new subscription."""
        # Get the plan
        plan = await self._uow.plans.get_by_tier(command.plan_tier)
        if plan is None:
            raise NotFoundError(f"Plan with tier {command.plan_tier.value} not found")

        # Verify organization exists
        organization = await self._uow.organizations.get_by_id(
            OrganizationId(value=command.organization_id)
        )
        if organization is None:
            raise NotFoundError(f"Organization {command.organization_id} not found")

        try:
            subscription, event = await self._domain_service.create_subscription(
                organization_id=OrganizationId(value=command.organization_id),
                plan=plan,
            )
        except InvalidOperationError as e:
            raise ValidationError(str(e)) from e

        await self._uow.subscriptions.save(subscription)
        await self._uow.commit()

        return self._to_response(subscription)

    async def cancel(self, command: CancelSubscriptionCommand) -> SubscriptionResponse:
        """Cancel a subscription."""
        subscription = await self._uow.subscriptions.get_by_id(
            SubscriptionId(value=command.subscription_id)
        )

        if subscription is None:
            raise NotFoundError(f"Subscription {command.subscription_id} not found")

        try:
            subscription.cancel(command.reason)
        except InvalidOperationError as e:
            raise ValidationError(str(e)) from e

        await self._uow.subscriptions.save(subscription)
        await self._uow.commit()

        return self._to_response(subscription)

    async def upgrade(self, command: UpgradeSubscriptionCommand) -> SubscriptionResponse:
        """Upgrade a subscription to a new plan."""
        subscription = await self._uow.subscriptions.get_by_id(
            SubscriptionId(value=command.subscription_id)
        )

        if subscription is None:
            raise NotFoundError(f"Subscription {command.subscription_id} not found")

        try:
            subscription, event = await self._domain_service.upgrade_subscription(
                subscription=subscription,
                new_plan_tier=command.new_plan_tier,
            )
        except InvalidOperationError as e:
            raise ValidationError(str(e)) from e

        await self._uow.subscriptions.save(subscription)
        await self._uow.commit()

        return self._to_response(subscription)

    async def get(self, query: GetSubscriptionQuery) -> SubscriptionResponse:
        """Get subscription by ID."""
        subscription = await self._uow.subscriptions.get_by_id(
            SubscriptionId(value=query.subscription_id)
        )

        if subscription is None:
            raise NotFoundError(f"Subscription {query.subscription_id} not found")

        return self._to_response(subscription)

    async def list_by_organization(
        self, query: ListOrganizationSubscriptionsQuery
    ) -> list[SubscriptionResponse]:
        """List subscriptions for an organization."""
        subscriptions = await self._uow.subscriptions.list_by_organization(
            organization_id=OrganizationId(value=query.organization_id),
            status=query.status,
        )
        return [self._to_response(s) for s in subscriptions]

    async def list_plans(self, query: ListPlansQuery) -> list[PlanResponse]:
        """List available plans."""
        if query.active_only:
            plans = await self._uow.plans.list_active()
        else:
            # For now, just return active plans
            plans = await self._uow.plans.list_active()

        return [self._plan_to_response(p) for p in plans]

