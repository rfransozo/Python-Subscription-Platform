import logging
from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config.settings import get_settings
from src.domain.shared.value_objects import Money
from src.domain.subscription.entities import Plan, PlanId
from src.domain.subscription.value_objects import BillingCycle, PlanTier
from src.infrastructure.api.middleware import logging_middleware, setup_exception_handlers
from src.infrastructure.api.routes import api_router
from src.infrastructure.api.routes.webhooks import router as webhook_router
from src.infrastructure.persistence.database import async_session_factory, init_db
from src.infrastructure.persistence.repositories import SQLAlchemyPlanRepository

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()


async def seed_plans() -> None:
    """Seed initial plans if they don't exist."""
    async with async_session_factory() as session:
        plan_repo = SQLAlchemyPlanRepository(session)
        
        # Check if plans already exist
        existing_plans = await plan_repo.list_active()
        if existing_plans:
            logger.info("Plans already seeded, skipping...")
            return

        plans = [
            Plan(
                id=PlanId.generate(),
                name="Free",
                tier=PlanTier.FREE,
                price=Money(amount=Decimal("0"), currency="USD"),
                billing_cycle=BillingCycle.MONTHLY,
                features=["1 user", "Basic support", "1GB storage"],
            ),
            Plan(
                id=PlanId.generate(),
                name="Basic",
                tier=PlanTier.BASIC,
                price=Money(amount=Decimal("9.99"), currency="USD"),
                billing_cycle=BillingCycle.MONTHLY,
                features=["5 users", "Email support", "10GB storage", "API access"],
            ),
            Plan(
                id=PlanId.generate(),
                name="Pro",
                tier=PlanTier.PRO,
                price=Money(amount=Decimal("29.99"), currency="USD"),
                billing_cycle=BillingCycle.MONTHLY,
                features=[
                    "25 users",
                    "Priority support",
                    "100GB storage",
                    "API access",
                    "Advanced analytics",
                ],
            ),
            Plan(
                id=PlanId.generate(),
                name="Enterprise",
                tier=PlanTier.ENTERPRISE,
                price=Money(amount=Decimal("99.99"), currency="USD"),
                billing_cycle=BillingCycle.MONTHLY,
                features=[
                    "Unlimited users",
                    "24/7 support",
                    "Unlimited storage",
                    "API access",
                    "Advanced analytics",
                    "Custom integrations",
                    "SLA",
                ],
            ),
        ]

        for plan in plans:
            await plan_repo.save(plan)
        
        await session.commit()
        logger.info("Seeded initial plans")


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore
    """Application lifespan handler."""
    logger.info("Starting up...")
    
    # Initialize database tables
    await init_db()
    logger.info("Database initialized")
    
    # Seed plans
    await seed_plans()
    
    yield
    
    logger.info("Shutting down...")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Subscription Platform API",
        description="Production-grade Subscription Billing & Orders API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.debug else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Custom middleware
    app.middleware("http")(logging_middleware)

    # Exception handlers
    setup_exception_handlers(app)

    # Routes
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    app.include_router(webhook_router, prefix="/webhooks", tags=["Webhooks"])

    @app.get("/health", tags=["Health"])
    async def health_check() -> dict[str, str]:
        """Health check endpoint."""
        return {"status": "healthy"}

    return app


app = create_app()

