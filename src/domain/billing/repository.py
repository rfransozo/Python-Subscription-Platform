from abc import ABC, abstractmethod

from src.domain.billing.entities import Invoice, InvoiceId, Payment, PaymentId
from src.domain.billing.value_objects import IdempotencyKey, InvoiceStatus
from src.domain.organization.entities import OrganizationId
from src.domain.subscription.entities import SubscriptionId


class InvoiceRepository(ABC):
    """Abstract repository for Invoice aggregate."""

    @abstractmethod
    async def get_by_id(self, invoice_id: InvoiceId) -> Invoice | None:
        """Get invoice by ID."""
        pass

    @abstractmethod
    async def save(self, invoice: Invoice) -> Invoice:
        """Save invoice (create or update)."""
        pass

    @abstractmethod
    async def delete(self, invoice_id: InvoiceId) -> None:
        """Delete invoice by ID."""
        pass

    @abstractmethod
    async def list_by_organization(
        self,
        organization_id: OrganizationId,
        status: InvoiceStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Invoice]:
        """List invoices for an organization."""
        pass

    @abstractmethod
    async def list_by_subscription(
        self,
        subscription_id: SubscriptionId,
        status: InvoiceStatus | None = None,
    ) -> list[Invoice]:
        """List invoices for a subscription."""
        pass

    @abstractmethod
    async def get_by_idempotency_key(self, key: IdempotencyKey) -> Invoice | None:
        """Get invoice by idempotency key."""
        pass

    @abstractmethod
    async def get_next_invoice_number(self) -> str:
        """Generate the next invoice number."""
        pass


class PaymentRepository(ABC):
    """Abstract repository for Payment entity."""

    @abstractmethod
    async def get_by_id(self, payment_id: PaymentId) -> Payment | None:
        """Get payment by ID."""
        pass

    @abstractmethod
    async def save(self, payment: Payment) -> Payment:
        """Save payment (create or update)."""
        pass

    @abstractmethod
    async def list_by_invoice(self, invoice_id: InvoiceId) -> list[Payment]:
        """List payments for an invoice."""
        pass

    @abstractmethod
    async def get_by_external_id(self, external_id: str) -> Payment | None:
        """Get payment by external provider ID."""
        pass

