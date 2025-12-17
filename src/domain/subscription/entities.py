from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from dateutil.relativedelta import relativedelta

from src.domain.organization.entities import OrganizationId
from src.domain.shared.entity import Entity
from src.domain.shared.exceptions import InvalidOperationError
from src.domain.shared.value_objects import EntityId, Money
from src.domain.subscription.events import (
    SubscriptionCancelled,
    SubscriptionCreated,
    SubscriptionExpired,
    SubscriptionRenewed,
    SubscriptionUpgraded,
)
from src.domain.subscription.value_objects import BillingCycle, PlanTier, SubscriptionStatus

if TYPE_CHECKING:
    pass


@dataclass(frozen=True)
class PlanId(EntityId):
    """Plan identifier."""

    @classmethod
    def generate(cls) -> "PlanId":
        return cls(value=uuid4())

    @classmethod
    def from_string(cls, value: str) -> "PlanId":
        return cls(value=UUID(value))


@dataclass(frozen=True)
class SubscriptionId(EntityId):
    """Subscription identifier."""

    @classmethod
    def generate(cls) -> "SubscriptionId":
        return cls(value=uuid4())

    @classmethod
    def from_string(cls, value: str) -> "SubscriptionId":
        return cls(value=UUID(value))


class Plan(Entity[PlanId]):
    """Plan entity representing a subscription plan."""

    def __init__(
        self,
        id: PlanId,
        name: str,
        tier: PlanTier,
        price: Money,
        billing_cycle: BillingCycle,
        features: list[str] | None = None,
        is_active: bool = True,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
    ) -> None:
        super().__init__(id, created_at, updated_at)
        self._name = name
        self._tier = tier
        self._price = price
        self._billing_cycle = billing_cycle
        self._features = features or []
        self._is_active = is_active

    @property
    def name(self) -> str:
        return self._name

    @property
    def tier(self) -> PlanTier:
        return self._tier

    @property
    def price(self) -> Money:
        return self._price

    @property
    def billing_cycle(self) -> BillingCycle:
        return self._billing_cycle

    @property
    def features(self) -> list[str]:
        return self._features.copy()

    @property
    def is_active(self) -> bool:
        return self._is_active

    def deactivate(self) -> None:
        """Deactivate the plan (no new subscriptions)."""
        self._is_active = False
        self._touch()


class Subscription(Entity[SubscriptionId]):
    """Subscription aggregate - manages subscription lifecycle."""

    def __init__(
        self,
        id: SubscriptionId,
        organization_id: OrganizationId,
        plan: Plan,
        status: SubscriptionStatus = SubscriptionStatus.ACTIVE,
        current_period_start: datetime | None = None,
        current_period_end: datetime | None = None,
        cancelled_at: datetime | None = None,
        cancellation_reason: str | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
    ) -> None:
        super().__init__(id, created_at, updated_at)
        self._organization_id = organization_id
        self._plan = plan
        self._status = status
        self._current_period_start = current_period_start or datetime.utcnow()
        self._current_period_end = current_period_end or self._calculate_period_end(
            self._current_period_start, plan.billing_cycle
        )
        self._cancelled_at = cancelled_at
        self._cancellation_reason = cancellation_reason

    @staticmethod
    def _calculate_period_end(start: datetime, billing_cycle: BillingCycle) -> datetime:
        """Calculate period end based on billing cycle."""
        return start + relativedelta(months=billing_cycle.months)

    @property
    def organization_id(self) -> OrganizationId:
        return self._organization_id

    @property
    def plan(self) -> Plan:
        return self._plan

    @property
    def status(self) -> SubscriptionStatus:
        return self._status

    @property
    def current_period_start(self) -> datetime:
        return self._current_period_start

    @property
    def current_period_end(self) -> datetime:
        return self._current_period_end

    @property
    def cancelled_at(self) -> datetime | None:
        return self._cancelled_at

    @property
    def cancellation_reason(self) -> str | None:
        return self._cancellation_reason

    @property
    def is_active(self) -> bool:
        return self._status == SubscriptionStatus.ACTIVE

    @property
    def days_remaining(self) -> int:
        """Days remaining in current period."""
        delta = self._current_period_end - datetime.utcnow()
        return max(0, delta.days)

    @classmethod
    def create(
        cls,
        organization_id: OrganizationId,
        plan: Plan,
    ) -> tuple["Subscription", SubscriptionCreated]:
        """Factory method to create a new subscription."""
        subscription_id = SubscriptionId.generate()
        subscription = cls(
            id=subscription_id,
            organization_id=organization_id,
            plan=plan,
        )
        event = SubscriptionCreated.create(
            subscription_id=subscription_id.value,
            organization_id=organization_id.value,
            plan_id=plan.id.value,
            plan_name=plan.name,
        )
        return subscription, event

    def cancel(self, reason: str) -> SubscriptionCancelled:
        """Cancel subscription at end of current period."""
        if self._status == SubscriptionStatus.CANCELLED:
            raise InvalidOperationError("Subscription is already cancelled")

        if self._status == SubscriptionStatus.EXPIRED:
            raise InvalidOperationError("Cannot cancel an expired subscription")

        if not self._status.can_transition_to(SubscriptionStatus.CANCELLED):
            raise InvalidOperationError(
                f"Cannot cancel subscription in {self._status.value} status"
            )

        self._status = SubscriptionStatus.CANCELLED
        self._cancelled_at = datetime.utcnow()
        self._cancellation_reason = reason
        self._touch()

        return SubscriptionCancelled.create(
            subscription_id=self._id.value,
            organization_id=self._organization_id.value,
            reason=reason,
            effective_date=self._current_period_end,
        )

    def upgrade(self, new_plan: Plan) -> SubscriptionUpgraded:
        """Upgrade to a new plan with proration."""
        if not self.is_active:
            raise InvalidOperationError("Can only upgrade active subscriptions")

        if not self._plan.tier.is_upgrade_to(new_plan.tier):
            raise InvalidOperationError(
                f"Cannot upgrade from {self._plan.tier.value} to {new_plan.tier.value}"
            )

        # Calculate proration
        proration_amount = self._calculate_proration(new_plan)

        old_plan = self._plan
        self._plan = new_plan
        self._touch()

        return SubscriptionUpgraded.create(
            subscription_id=self._id.value,
            organization_id=self._organization_id.value,
            old_plan_id=old_plan.id.value,
            new_plan_id=new_plan.id.value,
            proration_amount=proration_amount,
        )

    def _calculate_proration(self, new_plan: Plan) -> Money:
        """Calculate proration amount for plan change."""
        days_remaining = self.days_remaining
        total_days = (self._current_period_end - self._current_period_start).days

        if total_days == 0:
            return new_plan.price

        # Credit for unused portion of current plan
        daily_rate_old = self._plan.price.amount / total_days
        credit = daily_rate_old * days_remaining

        # Cost for remaining days on new plan
        daily_rate_new = new_plan.price.amount / total_days
        charge = daily_rate_new * days_remaining

        proration = charge - credit
        return Money(
            amount=max(Decimal("0"), proration),
            currency=new_plan.price.currency,
        )

    def renew(self) -> SubscriptionRenewed:
        """Renew subscription for next period."""
        if self._status == SubscriptionStatus.CANCELLED:
            raise InvalidOperationError("Cannot renew a cancelled subscription")

        if self._status == SubscriptionStatus.EXPIRED:
            raise InvalidOperationError("Cannot renew an expired subscription")

        new_start = self._current_period_end
        new_end = self._calculate_period_end(new_start, self._plan.billing_cycle)

        self._current_period_start = new_start
        self._current_period_end = new_end
        self._status = SubscriptionStatus.ACTIVE
        self._touch()

        return SubscriptionRenewed.create(
            subscription_id=self._id.value,
            organization_id=self._organization_id.value,
            new_period_start=new_start,
            new_period_end=new_end,
        )

    def mark_past_due(self) -> None:
        """Mark subscription as past due (payment failed)."""
        if not self._status.can_transition_to(SubscriptionStatus.PAST_DUE):
            raise InvalidOperationError(
                f"Cannot mark {self._status.value} subscription as past due"
            )
        self._status = SubscriptionStatus.PAST_DUE
        self._touch()

    def expire(self) -> SubscriptionExpired:
        """Expire the subscription."""
        if self._status == SubscriptionStatus.EXPIRED:
            raise InvalidOperationError("Subscription is already expired")

        self._status = SubscriptionStatus.EXPIRED
        self._touch()

        return SubscriptionExpired.create(
            subscription_id=self._id.value,
            organization_id=self._organization_id.value,
        )

    def pause(self) -> None:
        """Pause the subscription."""
        if not self._status.can_transition_to(SubscriptionStatus.PAUSED):
            raise InvalidOperationError(f"Cannot pause subscription in {self._status.value} status")
        self._status = SubscriptionStatus.PAUSED
        self._touch()

    def resume(self) -> None:
        """Resume a paused subscription."""
        if self._status != SubscriptionStatus.PAUSED:
            raise InvalidOperationError("Can only resume paused subscriptions")
        self._status = SubscriptionStatus.ACTIVE
        self._touch()

