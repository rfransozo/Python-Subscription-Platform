from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from src.application.billing.commands import (
    CreateInvoiceCommand,
    FinalizeInvoiceCommand,
    ProcessPaymentCommand,
)
from src.application.billing.queries import GetInvoiceQuery, ListOrganizationInvoicesQuery
from src.application.shared.exceptions import NotFoundError, ValidationError
from src.domain.billing.entities import Invoice, InvoiceId, Payment
from src.domain.billing.services import BillingDomainService
from src.domain.billing.value_objects import IdempotencyKey
from src.domain.organization.entities import OrganizationId
from src.domain.shared.exceptions import InvalidOperationError
from src.domain.subscription.entities import SubscriptionId
from src.infrastructure.persistence.unit_of_work import SQLAlchemyUnitOfWork


class LineItemResponse(BaseModel):
    """Response for invoice line item."""

    description: str
    quantity: int
    unit_price_amount: Decimal
    unit_price_currency: str
    total_amount: Decimal
    period_start: datetime | None
    period_end: datetime | None


class InvoiceResponse(BaseModel):
    """Response for invoice."""

    id: str
    subscription_id: str
    organization_id: str
    invoice_number: str | None
    status: str
    line_items: list[LineItemResponse]
    total_amount: Decimal
    total_currency: str
    due_date: datetime | None
    paid_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PaymentResponse(BaseModel):
    """Response for payment."""

    id: str
    invoice_id: str
    amount: Decimal
    currency: str
    status: str
    external_id: str | None
    created_at: datetime


class BillingHandler:
    """Handler for billing use cases."""

    def __init__(self, uow: SQLAlchemyUnitOfWork) -> None:
        self._uow = uow
        self._domain_service = BillingDomainService(
            invoice_repository=uow.invoices,
            payment_repository=uow.payments,
        )

    def _to_response(self, invoice: Invoice) -> InvoiceResponse:
        """Convert invoice entity to response."""
        return InvoiceResponse(
            id=str(invoice.id.value),
            subscription_id=str(invoice.subscription_id.value),
            organization_id=str(invoice.organization_id.value),
            invoice_number=invoice.invoice_number,
            status=invoice.status.value,
            line_items=[
                LineItemResponse(
                    description=li.description,
                    quantity=li.quantity,
                    unit_price_amount=li.unit_price.amount,
                    unit_price_currency=li.unit_price.currency,
                    total_amount=li.total.amount,
                    period_start=li.period_start,
                    period_end=li.period_end,
                )
                for li in invoice.line_items
            ],
            total_amount=invoice.total.amount,
            total_currency=invoice.total.currency,
            due_date=invoice.due_date,
            paid_at=invoice.paid_at,
            created_at=invoice.created_at,
            updated_at=invoice.updated_at,
        )

    async def create_invoice(self, command: CreateInvoiceCommand) -> InvoiceResponse:
        """Create an invoice for a subscription."""
        subscription = await self._uow.subscriptions.get_by_id(
            SubscriptionId(value=command.subscription_id)
        )

        if subscription is None:
            raise NotFoundError(f"Subscription {command.subscription_id} not found")

        idempotency_key = None
        if command.idempotency_key:
            idempotency_key = IdempotencyKey.from_string(command.idempotency_key)

        invoice = await self._domain_service.create_invoice_for_subscription(
            subscription=subscription,
            idempotency_key=idempotency_key,
        )

        await self._uow.invoices.save(invoice)
        await self._uow.commit()

        return self._to_response(invoice)

    async def finalize_invoice(self, command: FinalizeInvoiceCommand) -> InvoiceResponse:
        """Finalize a draft invoice."""
        invoice = await self._uow.invoices.get_by_id(InvoiceId(value=command.invoice_id))

        if invoice is None:
            raise NotFoundError(f"Invoice {command.invoice_id} not found")

        try:
            invoice = await self._domain_service.finalize_invoice(invoice)
        except InvalidOperationError as e:
            raise ValidationError(str(e)) from e

        await self._uow.invoices.save(invoice)
        await self._uow.commit()

        return self._to_response(invoice)

    async def process_payment(self, command: ProcessPaymentCommand) -> InvoiceResponse:
        """Process a payment for an invoice."""
        invoice = await self._uow.invoices.get_by_id(InvoiceId(value=command.invoice_id))

        if invoice is None:
            raise NotFoundError(f"Invoice {command.invoice_id} not found")

        # Create payment
        payment = Payment.create(
            invoice_id=invoice.id,
            amount=invoice.total,
        )

        if command.external_payment_id:
            payment.mark_processing(command.external_payment_id)

        try:
            invoice = await self._domain_service.process_payment(invoice, payment)
        except InvalidOperationError as e:
            raise ValidationError(str(e)) from e

        await self._uow.payments.save(payment)
        await self._uow.invoices.save(invoice)
        await self._uow.commit()

        return self._to_response(invoice)

    async def get_invoice(self, query: GetInvoiceQuery) -> InvoiceResponse:
        """Get invoice by ID."""
        invoice = await self._uow.invoices.get_by_id(InvoiceId(value=query.invoice_id))

        if invoice is None:
            raise NotFoundError(f"Invoice {query.invoice_id} not found")

        return self._to_response(invoice)

    async def list_by_organization(
        self, query: ListOrganizationInvoicesQuery
    ) -> list[InvoiceResponse]:
        """List invoices for an organization."""
        invoices = await self._uow.invoices.list_by_organization(
            organization_id=OrganizationId(value=query.organization_id),
            status=query.status,
            limit=query.limit,
            offset=query.offset,
        )
        return [self._to_response(i) for i in invoices]

