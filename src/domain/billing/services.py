from datetime import datetime, timedelta

from src.domain.billing.entities import Invoice, LineItem, Payment
from src.domain.billing.repository import InvoiceRepository, PaymentRepository
from src.domain.billing.value_objects import IdempotencyKey, InvoiceStatus
from src.domain.shared.exceptions import EntityNotFoundError, InvalidOperationError
from src.domain.subscription.entities import Subscription


class BillingDomainService:
    """Domain service for billing-related business logic."""

    def __init__(
        self,
        invoice_repository: InvoiceRepository,
        payment_repository: PaymentRepository,
    ) -> None:
        self._invoice_repo = invoice_repository
        self._payment_repo = payment_repository

    async def create_invoice_for_subscription(
        self,
        subscription: Subscription,
        idempotency_key: IdempotencyKey | None = None,
    ) -> Invoice:
        """Create an invoice for a subscription period."""
        # Check idempotency
        if idempotency_key:
            existing = await self._invoice_repo.get_by_idempotency_key(idempotency_key)
            if existing is not None:
                return existing

        # Create line item for subscription
        line_item = LineItem(
            description=f"Subscription: {subscription.plan.name}",
            quantity=1,
            unit_price=subscription.plan.price,
            period_start=subscription.current_period_start,
            period_end=subscription.current_period_end,
        )

        # Due date is typically a few days after invoice creation
        due_date = datetime.utcnow() + timedelta(days=7)

        invoice = Invoice.create(
            subscription_id=subscription.id,
            organization_id=subscription.organization_id,
            line_items=[line_item],
            due_date=due_date,
            idempotency_key=idempotency_key,
        )

        return invoice

    async def process_payment(
        self,
        invoice: Invoice,
        payment: Payment,
    ) -> Invoice:
        """Process a payment for an invoice."""
        if invoice.status not in (InvoiceStatus.OPEN, InvoiceStatus.UNCOLLECTIBLE):
            raise InvalidOperationError(
                f"Cannot process payment for invoice in {invoice.status.value} status"
            )

        if payment.amount.amount < invoice.total.amount:
            raise InvalidOperationError(
                f"Payment amount {payment.amount} is less than invoice total {invoice.total}"
            )

        payment.mark_succeeded()
        invoice.mark_paid()

        return invoice

    async def handle_payment_failure(
        self,
        invoice: Invoice,
        payment: Payment,
        failure_reason: str,
    ) -> Invoice:
        """Handle a failed payment attempt."""
        payment.mark_failed(failure_reason)

        # Check number of failed attempts
        payments = await self._payment_repo.list_by_invoice(invoice.id)
        failed_count = sum(1 for p in payments if p.status.value == "failed")

        # After 3 failed attempts, mark as uncollectible
        if failed_count >= 3:
            invoice.mark_uncollectible()

        return invoice

    async def get_outstanding_invoices(
        self,
        subscription: Subscription,
    ) -> list[Invoice]:
        """Get all outstanding (unpaid) invoices for a subscription."""
        invoices = await self._invoice_repo.list_by_subscription(
            subscription.id,
            status=InvoiceStatus.OPEN,
        )
        return invoices

    async def finalize_invoice(self, invoice: Invoice) -> Invoice:
        """Finalize a draft invoice."""
        if invoice.status != InvoiceStatus.DRAFT:
            raise InvalidOperationError("Can only finalize draft invoices")

        invoice_number = await self._invoice_repo.get_next_invoice_number()
        invoice.finalize(invoice_number)

        return invoice

