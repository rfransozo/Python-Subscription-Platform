from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from src.domain.billing.value_objects import IdempotencyKey, InvoiceStatus, PaymentStatus
from src.domain.organization.entities import OrganizationId
from src.domain.shared.entity import Entity
from src.domain.shared.exceptions import InvalidOperationError, ValidationError
from src.domain.shared.value_objects import EntityId, Money
from src.domain.subscription.entities import SubscriptionId


@dataclass(frozen=True)
class InvoiceId(EntityId):
    """Invoice identifier."""

    @classmethod
    def generate(cls) -> "InvoiceId":
        return cls(value=uuid4())

    @classmethod
    def from_string(cls, value: str) -> "InvoiceId":
        return cls(value=UUID(value))


@dataclass(frozen=True)
class PaymentId(EntityId):
    """Payment identifier."""

    @classmethod
    def generate(cls) -> "PaymentId":
        return cls(value=uuid4())

    @classmethod
    def from_string(cls, value: str) -> "PaymentId":
        return cls(value=UUID(value))


@dataclass
class LineItem:
    """Value object representing an invoice line item."""

    description: str
    quantity: int
    unit_price: Money
    period_start: datetime | None = None
    period_end: datetime | None = None

    @property
    def total(self) -> Money:
        """Calculate total for this line item."""
        return self.unit_price.multiply(Decimal(self.quantity))


class Invoice(Entity[InvoiceId]):
    """Invoice aggregate - manages billing and payment tracking."""

    def __init__(
        self,
        id: InvoiceId,
        subscription_id: SubscriptionId,
        organization_id: OrganizationId,
        line_items: list[LineItem] | None = None,
        status: InvoiceStatus = InvoiceStatus.DRAFT,
        idempotency_key: IdempotencyKey | None = None,
        due_date: datetime | None = None,
        paid_at: datetime | None = None,
        invoice_number: str | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
    ) -> None:
        super().__init__(id, created_at, updated_at)
        self._subscription_id = subscription_id
        self._organization_id = organization_id
        self._line_items = line_items or []
        self._status = status
        self._idempotency_key = idempotency_key
        self._due_date = due_date
        self._paid_at = paid_at
        self._invoice_number = invoice_number

    @property
    def subscription_id(self) -> SubscriptionId:
        return self._subscription_id

    @property
    def organization_id(self) -> OrganizationId:
        return self._organization_id

    @property
    def line_items(self) -> list[LineItem]:
        return self._line_items.copy()

    @property
    def status(self) -> InvoiceStatus:
        return self._status

    @property
    def idempotency_key(self) -> IdempotencyKey | None:
        return self._idempotency_key

    @property
    def due_date(self) -> datetime | None:
        return self._due_date

    @property
    def paid_at(self) -> datetime | None:
        return self._paid_at

    @property
    def invoice_number(self) -> str | None:
        return self._invoice_number

    @property
    def total(self) -> Money:
        """Calculate total invoice amount."""
        if not self._line_items:
            return Money.zero()
        total = Money.zero(self._line_items[0].unit_price.currency)
        for item in self._line_items:
            total = total.add(item.total)
        return total

    @property
    def is_paid(self) -> bool:
        return self._status == InvoiceStatus.PAID

    @classmethod
    def create(
        cls,
        subscription_id: SubscriptionId,
        organization_id: OrganizationId,
        line_items: list[LineItem],
        due_date: datetime,
        idempotency_key: IdempotencyKey | None = None,
    ) -> "Invoice":
        """Factory method to create a new invoice."""
        if not line_items:
            raise ValidationError("Invoice must have at least one line item")

        invoice = cls(
            id=InvoiceId.generate(),
            subscription_id=subscription_id,
            organization_id=organization_id,
            line_items=line_items,
            due_date=due_date,
            idempotency_key=idempotency_key or IdempotencyKey.generate(),
        )
        return invoice

    def add_line_item(self, item: LineItem) -> None:
        """Add a line item to the invoice."""
        if self._status != InvoiceStatus.DRAFT:
            raise InvalidOperationError("Can only add items to draft invoices")
        self._line_items.append(item)
        self._touch()

    def remove_line_item(self, index: int) -> None:
        """Remove a line item from the invoice."""
        if self._status != InvoiceStatus.DRAFT:
            raise InvalidOperationError("Can only remove items from draft invoices")
        if index < 0 or index >= len(self._line_items):
            raise ValidationError("Invalid line item index")
        self._line_items.pop(index)
        self._touch()

    def finalize(self, invoice_number: str) -> None:
        """Finalize the invoice (DRAFT -> OPEN)."""
        if self._status != InvoiceStatus.DRAFT:
            raise InvalidOperationError(f"Cannot finalize invoice in {self._status.value} status")

        if not self._line_items:
            raise ValidationError("Cannot finalize invoice without line items")

        self._status = InvoiceStatus.OPEN
        self._invoice_number = invoice_number
        self._touch()

    def mark_paid(self, paid_at: datetime | None = None) -> None:
        """Mark the invoice as paid."""
        if not self._status.can_transition_to(InvoiceStatus.PAID):
            raise InvalidOperationError(f"Cannot mark {self._status.value} invoice as paid")

        self._status = InvoiceStatus.PAID
        self._paid_at = paid_at or datetime.utcnow()
        self._touch()

    def void(self) -> None:
        """Void the invoice."""
        if not self._status.can_transition_to(InvoiceStatus.VOID):
            raise InvalidOperationError(f"Cannot void {self._status.value} invoice")

        self._status = InvoiceStatus.VOID
        self._touch()

    def mark_uncollectible(self) -> None:
        """Mark the invoice as uncollectible."""
        if not self._status.can_transition_to(InvoiceStatus.UNCOLLECTIBLE):
            raise InvalidOperationError(
                f"Cannot mark {self._status.value} invoice as uncollectible"
            )

        self._status = InvoiceStatus.UNCOLLECTIBLE
        self._touch()


class Payment(Entity[PaymentId]):
    """Payment entity tracking payment attempts."""

    def __init__(
        self,
        id: PaymentId,
        invoice_id: InvoiceId,
        amount: Money,
        status: PaymentStatus = PaymentStatus.PENDING,
        external_id: str | None = None,
        failure_reason: str | None = None,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
    ) -> None:
        super().__init__(id, created_at, updated_at)
        self._invoice_id = invoice_id
        self._amount = amount
        self._status = status
        self._external_id = external_id
        self._failure_reason = failure_reason

    @property
    def invoice_id(self) -> InvoiceId:
        return self._invoice_id

    @property
    def amount(self) -> Money:
        return self._amount

    @property
    def status(self) -> PaymentStatus:
        return self._status

    @property
    def external_id(self) -> str | None:
        return self._external_id

    @property
    def failure_reason(self) -> str | None:
        return self._failure_reason

    @classmethod
    def create(cls, invoice_id: InvoiceId, amount: Money) -> "Payment":
        """Factory method to create a new payment."""
        return cls(
            id=PaymentId.generate(),
            invoice_id=invoice_id,
            amount=amount,
        )

    def mark_processing(self, external_id: str) -> None:
        """Mark payment as processing."""
        self._status = PaymentStatus.PROCESSING
        self._external_id = external_id
        self._touch()

    def mark_succeeded(self) -> None:
        """Mark payment as succeeded."""
        self._status = PaymentStatus.SUCCEEDED
        self._touch()

    def mark_failed(self, reason: str) -> None:
        """Mark payment as failed."""
        self._status = PaymentStatus.FAILED
        self._failure_reason = reason
        self._touch()

    def refund(self) -> None:
        """Refund the payment."""
        if self._status != PaymentStatus.SUCCEEDED:
            raise InvalidOperationError("Can only refund succeeded payments")
        self._status = PaymentStatus.REFUNDED
        self._touch()

