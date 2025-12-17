from typing import Annotated

from fastapi import APIRouter, Depends

from src.application.subscription.handlers import PlanResponse, SubscriptionHandler
from src.application.subscription.queries import ListPlansQuery
from src.infrastructure.api.dependencies import get_subscription_handler

router = APIRouter()


@router.get(
    "",
    response_model=list[PlanResponse],
    summary="List available plans",
)
async def list_plans(
    handler: Annotated[SubscriptionHandler, Depends(get_subscription_handler)],
) -> list[PlanResponse]:
    """List all available subscription plans. Public endpoint."""
    query = ListPlansQuery(active_only=True)
    return await handler.list_plans(query)

