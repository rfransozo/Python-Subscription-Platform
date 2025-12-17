import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from src.infrastructure.external.payment_gateway import MockStripeClient, StripeEventType
from src.infrastructure.persistence.database import get_async_session
from src.infrastructure.persistence.unit_of_work import SQLAlchemyUnitOfWork
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter()


def get_stripe_client() -> MockStripeClient:
    """Get Stripe client instance."""
    return MockStripeClient()


@router.post(
    "/stripe",
    status_code=status.HTTP_200_OK,
    summary="Stripe webhook endpoint",
)
async def stripe_webhook(
    request: Request,
    stripe_signature: Annotated[str, Header(alias="Stripe-Signature")],
    session: Annotated[AsyncSession, Depends(get_async_session)],
    stripe_client: Annotated[MockStripeClient, Depends(get_stripe_client)],
) -> dict[str, str]:
    """
    Handle Stripe webhook events.
    
    Supported events:
    - invoice.paid: Mark invoice as paid
    - invoice.payment_failed: Handle payment failure
    - customer.subscription.updated: Update subscription status
    - customer.subscription.deleted: Handle subscription cancellation
    """
    payload = await request.body()
    payload_str = payload.decode("utf-8")

    # Verify signature
    event = stripe_client.parse_event(payload_str, stripe_signature)
    if event is None:
        logger.warning("Invalid webhook signature")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid signature",
        )

    logger.info(f"Received Stripe event: {event.type} ({event.id})")

    uow = SQLAlchemyUnitOfWork(session)

    try:
        if event.type == StripeEventType.INVOICE_PAID.value:
            await handle_invoice_paid(event.data["object"], uow)
        elif event.type == StripeEventType.INVOICE_PAYMENT_FAILED.value:
            await handle_payment_failed(event.data["object"], uow)
        elif event.type == StripeEventType.SUBSCRIPTION_UPDATED.value:
            await handle_subscription_updated(event.data["object"], uow)
        elif event.type == StripeEventType.SUBSCRIPTION_DELETED.value:
            await handle_subscription_deleted(event.data["object"], uow)
        else:
            logger.info(f"Unhandled event type: {event.type}")

        await uow.commit()
    except Exception as e:
        logger.error(f"Error processing webhook: {e}")
        await uow.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook processing failed",
        )

    return {"status": "received"}


async def handle_invoice_paid(data: dict, uow: SQLAlchemyUnitOfWork) -> None:
    """Handle invoice.paid event."""
    logger.info(f"Processing invoice.paid: {data.get('id')}")
    
    # In a real implementation, you would:
    # 1. Find the invoice by external ID
    # 2. Mark it as paid
    # 3. Update the subscription if needed
    
    # For now, just log the event
    logger.info(f"Invoice {data.get('id')} marked as paid")


async def handle_payment_failed(data: dict, uow: SQLAlchemyUnitOfWork) -> None:
    """Handle invoice.payment_failed event."""
    logger.info(f"Processing payment_failed: {data.get('id')}")
    
    # In a real implementation, you would:
    # 1. Find the invoice
    # 2. Record the failed payment attempt
    # 3. Potentially mark subscription as past_due
    
    failure_message = data.get("last_payment_error", {}).get("message", "Unknown error")
    logger.warning(f"Payment failed for invoice {data.get('id')}: {failure_message}")


async def handle_subscription_updated(data: dict, uow: SQLAlchemyUnitOfWork) -> None:
    """Handle customer.subscription.updated event."""
    logger.info(f"Processing subscription_updated: {data.get('id')}")
    
    # In a real implementation, you would:
    # 1. Find the subscription by external ID
    # 2. Update its status based on the event data
    
    new_status = data.get("status")
    logger.info(f"Subscription {data.get('id')} updated to status: {new_status}")


async def handle_subscription_deleted(data: dict, uow: SQLAlchemyUnitOfWork) -> None:
    """Handle customer.subscription.deleted event."""
    logger.info(f"Processing subscription_deleted: {data.get('id')}")
    
    # In a real implementation, you would:
    # 1. Find the subscription by external ID
    # 2. Mark it as cancelled/expired
    
    logger.info(f"Subscription {data.get('id')} has been deleted/cancelled")

