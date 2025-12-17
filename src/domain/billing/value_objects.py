from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from uuid import uuid4


class InvoiceStatus(str, Enum):
    """Status of an invoice."""

    DRAFT = "draft"  # Being prepared
    OPEN = "open"  # Finalized, awaiting payment
    PAID = "paid"  # Payment received
    VOID = "void"  # Cancelled/voided
    UNCOLLECTIBLE = "uncollectible"  # Payment failed, given up

    def can_transition_to(self, new_status: "InvoiceStatus") -> bool:
        """Check if transition to new status is valid."""
        valid_transitions = {
            InvoiceStatus.DRAFT: {InvoiceStatus.OPEN, InvoiceStatus.VOID},
            InvoiceStatus.OPEN: {
                InvoiceStatus.PAID,
                InvoiceStatus.VOID,
                InvoiceStatus.UNCOLLECTIBLE,
            },
            InvoiceStatus.PAID: set(),  # Terminal state
            InvoiceStatus.VOID: set(),  # Terminal state
            InvoiceStatus.UNCOLLECTIBLE: {InvoiceStatus.PAID},  # Can still be paid
        }
        return new_status in valid_transitions.get(self, set())


class PaymentStatus(str, Enum):
    """Status of a payment."""

    PENDING = "pending"
    PROCESSING = "processing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    REFUNDED = "refunded"


@dataclass(frozen=True)
class IdempotencyKey:
    """Value object for idempotency in billing operations."""

    value: str
    created_at: datetime
    expires_at: datetime

    @classmethod
    def generate(cls, ttl_hours: int = 24) -> "IdempotencyKey":
        """Generate a new idempotency key with TTL."""
        now = datetime.utcnow()
        return cls(
            value=str(uuid4()),
            created_at=now,
            expires_at=now + timedelta(hours=ttl_hours),
        )

    @classmethod
    def from_string(cls, value: str, ttl_hours: int = 24) -> "IdempotencyKey":
        """Create idempotency key from string value."""
        now = datetime.utcnow()
        return cls(
            value=value,
            created_at=now,
            expires_at=now + timedelta(hours=ttl_hours),
        )

    def is_expired(self) -> bool:
        """Check if the idempotency key has expired."""
        return datetime.utcnow() > self.expires_at

    def __str__(self) -> str:
        return self.value

