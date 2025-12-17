from abc import ABC, abstractmethod

from src.domain.billing.repository import InvoiceRepository, PaymentRepository
from src.domain.organization.repository import OrganizationRepository
from src.domain.subscription.repository import PlanRepository, SubscriptionRepository
from src.domain.user.repository import UserRepository


class UnitOfWork(ABC):
    """Abstract Unit of Work interface."""

    users: UserRepository
    organizations: OrganizationRepository
    plans: PlanRepository
    subscriptions: SubscriptionRepository
    invoices: InvoiceRepository
    payments: PaymentRepository

    @abstractmethod
    async def commit(self) -> None:
        """Commit the current transaction."""
        pass

    @abstractmethod
    async def rollback(self) -> None:
        """Rollback the current transaction."""
        pass

    @abstractmethod
    async def __aenter__(self) -> "UnitOfWork":
        pass

    @abstractmethod
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:  # type: ignore
        pass

