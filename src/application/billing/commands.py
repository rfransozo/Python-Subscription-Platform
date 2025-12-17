from uuid import UUID

from pydantic import BaseModel


class CreateInvoiceCommand(BaseModel):
    """Command to create an invoice for a subscription."""

    subscription_id: UUID
    idempotency_key: str | None = None


class FinalizeInvoiceCommand(BaseModel):
    """Command to finalize a draft invoice."""

    invoice_id: UUID


class ProcessPaymentCommand(BaseModel):
    """Command to process a payment for an invoice."""

    invoice_id: UUID
    external_payment_id: str | None = None

