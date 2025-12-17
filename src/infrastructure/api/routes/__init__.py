from fastapi import APIRouter

from src.infrastructure.api.routes import auth, billing, organizations, plans, subscriptions

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(organizations.router, prefix="/organizations", tags=["Organizations"])
api_router.include_router(plans.router, prefix="/plans", tags=["Plans"])
api_router.include_router(subscriptions.router, prefix="/subscriptions", tags=["Subscriptions"])
api_router.include_router(billing.router, prefix="/invoices", tags=["Billing"])

