from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.persistence.repositories import (
    SQLAlchemyInvoiceRepository,
    SQLAlchemyOrganizationRepository,
    SQLAlchemyPaymentRepository,
    SQLAlchemyPlanRepository,
    SQLAlchemySubscriptionRepository,
    SQLAlchemyUserRepository,
)


class SQLAlchemyUnitOfWork:
    """Unit of Work pattern implementation for SQLAlchemy."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self.users = SQLAlchemyUserRepository(session)
        self.organizations = SQLAlchemyOrganizationRepository(session)
        self.plans = SQLAlchemyPlanRepository(session)
        self.subscriptions = SQLAlchemySubscriptionRepository(session)
        self.invoices = SQLAlchemyInvoiceRepository(session)
        self.payments = SQLAlchemyPaymentRepository(session)

    async def commit(self) -> None:
        """Commit the current transaction."""
        await self._session.commit()

    async def rollback(self) -> None:
        """Rollback the current transaction."""
        await self._session.rollback()

    async def __aenter__(self) -> "SQLAlchemyUnitOfWork":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:  # type: ignore
        if exc_type is not None:
            await self.rollback()

