from uuid import UUID

from pydantic import BaseModel

from src.domain.billing.value_objects import InvoiceStatus


class GetInvoiceQuery(BaseModel):
    """Query to get an invoice by ID."""

    invoice_id: UUID


class ListOrganizationInvoicesQuery(BaseModel):
    """Query to list invoices for an organization."""

    organization_id: UUID
    status: InvoiceStatus | None = None
    limit: int = 50
    offset: int = 0

