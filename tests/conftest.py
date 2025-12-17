import asyncio
from collections.abc import AsyncGenerator, Generator
from decimal import Decimal
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.config.settings import Settings
from src.domain.shared.value_objects import Money
from src.domain.subscription.entities import Plan, PlanId
from src.domain.subscription.value_objects import BillingCycle, PlanTier
from src.infrastructure.persistence.database import Base, get_async_session
from src.infrastructure.persistence.repositories import SQLAlchemyPlanRepository


# Test database URL (use SQLite for tests)
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def test_engine():
    """Create a test database engine."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    async_session = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    
    async with async_session() as session:
        yield session


@pytest_asyncio.fixture(scope="function")
async def seeded_session(test_session: AsyncSession) -> AsyncSession:
    """Session with seeded plans."""
    plan_repo = SQLAlchemyPlanRepository(test_session)
    
    plans = [
        Plan(
            id=PlanId.generate(),
            name="Free",
            tier=PlanTier.FREE,
            price=Money(amount=Decimal("0"), currency="USD"),
            billing_cycle=BillingCycle.MONTHLY,
            features=["1 user"],
        ),
        Plan(
            id=PlanId.generate(),
            name="Basic",
            tier=PlanTier.BASIC,
            price=Money(amount=Decimal("9.99"), currency="USD"),
            billing_cycle=BillingCycle.MONTHLY,
            features=["5 users"],
        ),
        Plan(
            id=PlanId.generate(),
            name="Pro",
            tier=PlanTier.PRO,
            price=Money(amount=Decimal("29.99"), currency="USD"),
            billing_cycle=BillingCycle.MONTHLY,
            features=["25 users"],
        ),
    ]
    
    for plan in plans:
        await plan_repo.save(plan)
    
    await test_session.commit()
    return test_session


@pytest_asyncio.fixture(scope="function")
async def client(seeded_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Create a test HTTP client."""
    from src.infrastructure.api.main import create_app
    
    app = create_app()
    
    # Override the database session dependency
    async def override_get_session():
        yield seeded_session
    
    app.dependency_overrides[get_async_session] = override_get_session
    
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client

