from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status

from src.application.billing.commands import (
    CreateInvoiceCommand,
    FinalizeInvoiceCommand,
    ProcessPaymentCommand,
)
from src.application.billing.handlers import BillingHandler, InvoiceResponse
from src.application.billing.queries import GetInvoiceQuery, ListOrganizationInvoicesQuery
from src.domain.billing.value_objects import InvoiceStatus
from src.domain.organization.value_objects import Role
from src.domain.user.entities import User
from src.infrastructure.api.dependencies import get_billing_handler
from src.infrastructure.auth.permissions import require_role

router = APIRouter()


@router.get(
    "/organization/{organization_id}",
    response_model=list[InvoiceResponse],
    summary="List organization invoices",
)
async def list_organization_invoices(
    organization_id: UUID,
    handler: Annotated[BillingHandler, Depends(get_billing_handler)],
    _: Annotated[User, Depends(require_role(Role.MEMBER))],
    status_filter: InvoiceStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[InvoiceResponse]:
    """List all invoices for an organization. Requires membership."""
    query = ListOrganizationInvoicesQuery(
        organization_id=organization_id,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return await handler.list_by_organization(query)


@router.get(
    "/{invoice_id}",
    response_model=InvoiceResponse,
    summary="Get invoice",
)
async def get_invoice(
    invoice_id: UUID,
    handler: Annotated[BillingHandler, Depends(get_billing_handler)],
) -> InvoiceResponse:
    """Get invoice details."""
    query = GetInvoiceQuery(invoice_id=invoice_id)
    return await handler.get_invoice(query)


@router.post(
    "/subscription/{subscription_id}",
    response_model=InvoiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create invoice",
)
async def create_invoice(
    subscription_id: UUID,
    handler: Annotated[BillingHandler, Depends(get_billing_handler)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> InvoiceResponse:
    """Create an invoice for a subscription."""
    command = CreateInvoiceCommand(
        subscription_id=subscription_id,
        idempotency_key=idempotency_key,
    )
    return await handler.create_invoice(command)


@router.post(
    "/{invoice_id}/finalize",
    response_model=InvoiceResponse,
    summary="Finalize invoice",
)
async def finalize_invoice(
    invoice_id: UUID,
    handler: Annotated[BillingHandler, Depends(get_billing_handler)],
) -> InvoiceResponse:
    """Finalize a draft invoice."""
    command = FinalizeInvoiceCommand(invoice_id=invoice_id)
    return await handler.finalize_invoice(command)


@router.post(
    "/{invoice_id}/pay",
    response_model=InvoiceResponse,
    summary="Process payment",
)
async def process_payment(
    invoice_id: UUID,
    handler: Annotated[BillingHandler, Depends(get_billing_handler)],
    external_payment_id: str | None = None,
) -> InvoiceResponse:
    """Process payment for an invoice."""
    command = ProcessPaymentCommand(
        invoice_id=invoice_id,
        external_payment_id=external_payment_id,
    )
    return await handler.process_payment(command)

