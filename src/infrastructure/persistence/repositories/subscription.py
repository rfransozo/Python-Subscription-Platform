from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.domain.organization.entities import OrganizationId
from src.domain.shared.value_objects import Money
from src.domain.subscription.entities import Plan, PlanId, Subscription, SubscriptionId
from src.domain.subscription.repository import PlanRepository, SubscriptionRepository
from src.domain.subscription.value_objects import PlanTier, SubscriptionStatus
from src.infrastructure.persistence.models import PlanModel, SubscriptionModel


class SQLAlchemyPlanRepository(PlanRepository):
    """SQLAlchemy implementation of PlanRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_entity(self, model: PlanModel) -> Plan:
        """Convert SQLAlchemy model to domain entity."""
        return Plan(
            id=PlanId(value=model.id),
            name=model.name,
            tier=model.tier,
            price=Money(amount=model.price_amount, currency=model.price_currency),
            billing_cycle=model.billing_cycle,
            features=list(model.features) if model.features else [],
            is_active=model.is_active,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    def _to_model(self, entity: Plan) -> PlanModel:
        """Convert domain entity to SQLAlchemy model."""
        return PlanModel(
            id=entity.id.value,
            name=entity.name,
            tier=entity.tier,
            price_amount=entity.price.amount,
            price_currency=entity.price.currency,
            billing_cycle=entity.billing_cycle,
            features=entity.features,
            is_active=entity.is_active,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )

    async def get_by_id(self, plan_id: PlanId) -> Plan | None:
        """Get plan by ID."""
        result = await self._session.execute(
            select(PlanModel).where(PlanModel.id == plan_id.value)
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def save(self, plan: Plan) -> Plan:
        """Save plan (create or update)."""
        existing = await self._session.get(PlanModel, plan.id.value)

        if existing:
            existing.name = plan.name
            existing.tier = plan.tier
            existing.price_amount = plan.price.amount
            existing.price_currency = plan.price.currency
            existing.billing_cycle = plan.billing_cycle
            existing.features = plan.features
            existing.is_active = plan.is_active
            existing.updated_at = plan.updated_at
            await self._session.flush()
            return self._to_entity(existing)
        else:
            model = self._to_model(plan)
            self._session.add(model)
            await self._session.flush()
            return self._to_entity(model)

    async def list_active(self) -> list[Plan]:
        """List all active plans."""
        result = await self._session.execute(
            select(PlanModel)
            .where(PlanModel.is_active == True)  # noqa: E712
            .order_by(PlanModel.tier)
        )
        models = result.scalars().all()
        return [self._to_entity(m) for m in models]

    async def get_by_tier(self, tier: PlanTier) -> Plan | None:
        """Get plan by tier."""
        result = await self._session.execute(
            select(PlanModel).where(PlanModel.tier == tier, PlanModel.is_active == True)  # noqa: E712
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None


class SQLAlchemySubscriptionRepository(SubscriptionRepository):
    """SQLAlchemy implementation of SubscriptionRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_entity(self, model: SubscriptionModel, plan: Plan) -> Subscription:
        """Convert SQLAlchemy model to domain entity."""
        return Subscription(
            id=SubscriptionId(value=model.id),
            organization_id=OrganizationId(value=model.organization_id),
            plan=plan,
            status=model.status,
            current_period_start=model.current_period_start,
            current_period_end=model.current_period_end,
            cancelled_at=model.cancelled_at,
            cancellation_reason=model.cancellation_reason,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    def _plan_to_entity(self, model: PlanModel) -> Plan:
        """Convert plan model to domain entity."""
        return Plan(
            id=PlanId(value=model.id),
            name=model.name,
            tier=model.tier,
            price=Money(amount=model.price_amount, currency=model.price_currency),
            billing_cycle=model.billing_cycle,
            features=list(model.features) if model.features else [],
            is_active=model.is_active,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def get_by_id(self, subscription_id: SubscriptionId) -> Subscription | None:
        """Get subscription by ID."""
        result = await self._session.execute(
            select(SubscriptionModel)
            .options(selectinload(SubscriptionModel.plan))
            .where(SubscriptionModel.id == subscription_id.value)
        )
        model = result.scalar_one_or_none()
        if not model:
            return None
        plan = self._plan_to_entity(model.plan)
        return self._to_entity(model, plan)

    async def save(self, subscription: Subscription) -> Subscription:
        """Save subscription (create or update)."""
        existing = await self._session.get(SubscriptionModel, subscription.id.value)

        if existing:
            existing.plan_id = subscription.plan.id.value
            existing.status = subscription.status
            existing.current_period_start = subscription.current_period_start
            existing.current_period_end = subscription.current_period_end
            existing.cancelled_at = subscription.cancelled_at
            existing.cancellation_reason = subscription.cancellation_reason
            existing.updated_at = subscription.updated_at
            await self._session.flush()
            
            # Reload with plan
            result = await self._session.execute(
                select(SubscriptionModel)
                .options(selectinload(SubscriptionModel.plan))
                .where(SubscriptionModel.id == subscription.id.value)
            )
            model = result.scalar_one()
            plan = self._plan_to_entity(model.plan)
            return self._to_entity(model, plan)
        else:
            model = SubscriptionModel(
                id=subscription.id.value,
                organization_id=subscription.organization_id.value,
                plan_id=subscription.plan.id.value,
                status=subscription.status,
                current_period_start=subscription.current_period_start,
                current_period_end=subscription.current_period_end,
                cancelled_at=subscription.cancelled_at,
                cancellation_reason=subscription.cancellation_reason,
                created_at=subscription.created_at,
                updated_at=subscription.updated_at,
            )
            self._session.add(model)
            await self._session.flush()
            return subscription

    async def delete(self, subscription_id: SubscriptionId) -> None:
        """Delete subscription by ID."""
        result = await self._session.execute(
            select(SubscriptionModel).where(SubscriptionModel.id == subscription_id.value)
        )
        model = result.scalar_one_or_none()
        if model:
            await self._session.delete(model)
            await self._session.flush()

    async def list_by_organization(
        self,
        organization_id: OrganizationId,
        status: SubscriptionStatus | None = None,
    ) -> list[Subscription]:
        """List subscriptions for an organization."""
        query = (
            select(SubscriptionModel)
            .options(selectinload(SubscriptionModel.plan))
            .where(SubscriptionModel.organization_id == organization_id.value)
        )
        if status:
            query = query.where(SubscriptionModel.status == status)

        result = await self._session.execute(query)
        models = result.scalars().all()
        return [
            self._to_entity(m, self._plan_to_entity(m.plan))
            for m in models
        ]

    async def get_active_by_organization(
        self, organization_id: OrganizationId
    ) -> Subscription | None:
        """Get the active subscription for an organization."""
        result = await self._session.execute(
            select(SubscriptionModel)
            .options(selectinload(SubscriptionModel.plan))
            .where(
                SubscriptionModel.organization_id == organization_id.value,
                SubscriptionModel.status == SubscriptionStatus.ACTIVE,
            )
        )
        model = result.scalar_one_or_none()
        if not model:
            return None
        plan = self._plan_to_entity(model.plan)
        return self._to_entity(model, plan)

