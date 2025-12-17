from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from src.domain.organization.entities import OrganizationId
from src.domain.shared.value_objects import Money


@dataclass(frozen=True)
class DomainEvent:
    """Base class for domain events."""

    event_id: UUID
    occurred_at: datetime

    @classmethod
    def create(cls, **kwargs) -> "DomainEvent":  # type: ignore
        return cls(
            event_id=uuid4(),
            occurred_at=datetime.utcnow(),
            **kwargs,
        )


@dataclass(frozen=True)
class SubscriptionCreated(DomainEvent):
    """Event raised when a subscription is created."""

    subscription_id: UUID
    organization_id: UUID
    plan_id: UUID
    plan_name: str


@dataclass(frozen=True)
class SubscriptionCancelled(DomainEvent):
    """Event raised when a subscription is cancelled."""

    subscription_id: UUID
    organization_id: UUID
    reason: str
    effective_date: datetime


@dataclass(frozen=True)
class SubscriptionUpgraded(DomainEvent):
    """Event raised when a subscription is upgraded."""

    subscription_id: UUID
    organization_id: UUID
    old_plan_id: UUID
    new_plan_id: UUID
    proration_amount: Money


@dataclass(frozen=True)
class SubscriptionRenewed(DomainEvent):
    """Event raised when a subscription is renewed."""

    subscription_id: UUID
    organization_id: UUID
    new_period_start: datetime
    new_period_end: datetime


@dataclass(frozen=True)
class SubscriptionExpired(DomainEvent):
    """Event raised when a subscription expires."""

    subscription_id: UUID
    organization_id: UUID

