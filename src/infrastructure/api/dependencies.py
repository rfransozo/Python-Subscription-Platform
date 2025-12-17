from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.auth.handlers import AuthHandler
from src.application.billing.handlers import BillingHandler
from src.application.organization.handlers import OrganizationHandler
from src.application.subscription.handlers import SubscriptionHandler
from src.infrastructure.persistence.database import get_async_session
from src.infrastructure.persistence.unit_of_work import SQLAlchemyUnitOfWork


async def get_unit_of_work(
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> AsyncGenerator[SQLAlchemyUnitOfWork, None]:
    """Get Unit of Work instance."""
    uow = SQLAlchemyUnitOfWork(session)
    try:
        yield uow
    finally:
        pass  # Session cleanup handled by get_async_session


async def get_auth_handler(
    uow: Annotated[SQLAlchemyUnitOfWork, Depends(get_unit_of_work)],
) -> AuthHandler:
    """Get AuthHandler instance."""
    return AuthHandler(uow)


async def get_organization_handler(
    uow: Annotated[SQLAlchemyUnitOfWork, Depends(get_unit_of_work)],
) -> OrganizationHandler:
    """Get OrganizationHandler instance."""
    return OrganizationHandler(uow)


async def get_subscription_handler(
    uow: Annotated[SQLAlchemyUnitOfWork, Depends(get_unit_of_work)],
) -> SubscriptionHandler:
    """Get SubscriptionHandler instance."""
    return SubscriptionHandler(uow)


async def get_billing_handler(
    uow: Annotated[SQLAlchemyUnitOfWork, Depends(get_unit_of_work)],
) -> BillingHandler:
    """Get BillingHandler instance."""
    return BillingHandler(uow)

