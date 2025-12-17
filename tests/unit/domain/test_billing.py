from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from src.domain.billing.entities import Invoice, InvoiceId, LineItem, Payment, PaymentId
from src.domain.billing.value_objects import IdempotencyKey, InvoiceStatus, PaymentStatus
from src.domain.organization.entities import OrganizationId
from src.domain.shared.exceptions import InvalidOperationError, ValidationError
from src.domain.shared.value_objects import Money
from src.domain.subscription.entities import SubscriptionId


@pytest.fixture
def line_item() -> LineItem:
    """Create a line item for testing."""
    return LineItem(
        description="Monthly subscription",
        quantity=1,
        unit_price=Money(amount=Decimal("29.99"), currency="USD"),
        period_start=datetime.utcnow(),
        period_end=datetime.utcnow() + timedelta(days=30),
    )


@pytest.fixture
def draft_invoice(line_item: LineItem) -> Invoice:
    """Create a draft invoice for testing."""
    return Invoice.create(
        subscription_id=SubscriptionId.generate(),
        organization_id=OrganizationId.generate(),
        line_items=[line_item],
        due_date=datetime.utcnow() + timedelta(days=7),
    )


class TestLineItem:
    """Tests for line items."""

    def test_line_item_total_calculation(self) -> None:
        """Test that line item total is calculated correctly."""
        item = LineItem(
            description="Test item",
            quantity=3,
            unit_price=Money(amount=Decimal("10.00"), currency="USD"),
        )

        assert item.total.amount == Decimal("30.00")
        assert item.total.currency == "USD"


class TestInvoiceCreation:
    """Tests for invoice creation."""

    def test_create_invoice_with_line_items(self, line_item: LineItem) -> None:
        """Test creating an invoice with line items."""
        invoice = Invoice.create(
            subscription_id=SubscriptionId.generate(),
            organization_id=OrganizationId.generate(),
            line_items=[line_item],
            due_date=datetime.utcnow() + timedelta(days=7),
        )

        assert invoice.status == InvoiceStatus.DRAFT
        assert len(invoice.line_items) == 1
        assert invoice.idempotency_key is not None

    def test_create_invoice_without_line_items_raises_error(self) -> None:
        """Test that creating an invoice without line items raises error."""
        with pytest.raises(ValidationError, match="line item"):
            Invoice.create(
                subscription_id=SubscriptionId.generate(),
                organization_id=OrganizationId.generate(),
                line_items=[],
                due_date=datetime.utcnow() + timedelta(days=7),
            )

    def test_invoice_total_calculation(self, draft_invoice: Invoice) -> None:
        """Test that invoice total is calculated correctly."""
        assert draft_invoice.total.amount == Decimal("29.99")


class TestInvoiceLineItemManagement:
    """Tests for invoice line item management."""

    def test_add_line_item_to_draft(self, draft_invoice: Invoice) -> None:
        """Test adding a line item to a draft invoice."""
        new_item = LineItem(
            description="Additional item",
            quantity=1,
            unit_price=Money(amount=Decimal("5.00"), currency="USD"),
        )

        draft_invoice.add_line_item(new_item)

        assert len(draft_invoice.line_items) == 2
        assert draft_invoice.total.amount == Decimal("34.99")

    def test_add_line_item_to_non_draft_raises_error(
        self, draft_invoice: Invoice
    ) -> None:
        """Test that adding line item to non-draft invoice raises error."""
        draft_invoice.finalize("INV-001")

        new_item = LineItem(
            description="Additional item",
            quantity=1,
            unit_price=Money(amount=Decimal("5.00"), currency="USD"),
        )

        with pytest.raises(InvalidOperationError, match="draft"):
            draft_invoice.add_line_item(new_item)


class TestInvoiceStatusTransitions:
    """Tests for invoice status transitions."""

    def test_finalize_draft_invoice(self, draft_invoice: Invoice) -> None:
        """Test finalizing a draft invoice."""
        draft_invoice.finalize("INV-2024-000001")

        assert draft_invoice.status == InvoiceStatus.OPEN
        assert draft_invoice.invoice_number == "INV-2024-000001"

    def test_finalize_non_draft_raises_error(self, draft_invoice: Invoice) -> None:
        """Test that finalizing a non-draft invoice raises error."""
        draft_invoice.finalize("INV-001")

        with pytest.raises(InvalidOperationError):
            draft_invoice.finalize("INV-002")

    def test_mark_paid_from_open(self, draft_invoice: Invoice) -> None:
        """Test marking an open invoice as paid."""
        draft_invoice.finalize("INV-001")
        draft_invoice.mark_paid()

        assert draft_invoice.status == InvoiceStatus.PAID
        assert draft_invoice.paid_at is not None
        assert draft_invoice.is_paid

    def test_mark_paid_from_draft_raises_error(self, draft_invoice: Invoice) -> None:
        """Test that marking a draft invoice as paid raises error."""
        with pytest.raises(InvalidOperationError):
            draft_invoice.mark_paid()

    def test_void_draft_invoice(self, draft_invoice: Invoice) -> None:
        """Test voiding a draft invoice."""
        draft_invoice.void()
        assert draft_invoice.status == InvoiceStatus.VOID

    def test_void_open_invoice(self, draft_invoice: Invoice) -> None:
        """Test voiding an open invoice."""
        draft_invoice.finalize("INV-001")
        draft_invoice.void()
        assert draft_invoice.status == InvoiceStatus.VOID

    def test_void_paid_invoice_raises_error(self, draft_invoice: Invoice) -> None:
        """Test that voiding a paid invoice raises error."""
        draft_invoice.finalize("INV-001")
        draft_invoice.mark_paid()

        with pytest.raises(InvalidOperationError):
            draft_invoice.void()


class TestIdempotencyKey:
    """Tests for idempotency key."""

    def test_idempotency_key_generation(self) -> None:
        """Test idempotency key generation."""
        key = IdempotencyKey.generate()

        assert key.value is not None
        assert key.created_at is not None
        assert key.expires_at > key.created_at

    def test_idempotency_key_expiration(self) -> None:
        """Test idempotency key expiration check."""
        # Create a key that expires immediately
        key = IdempotencyKey(
            value="test",
            created_at=datetime.utcnow() - timedelta(hours=25),
            expires_at=datetime.utcnow() - timedelta(hours=1),
        )

        assert key.is_expired()

    def test_idempotency_key_not_expired(self) -> None:
        """Test that a fresh key is not expired."""
        key = IdempotencyKey.generate()
        assert not key.is_expired()


class TestPayment:
    """Tests for payment entity."""

    def test_create_payment(self) -> None:
        """Test creating a payment."""
        invoice_id = InvoiceId.generate()
        payment = Payment.create(
            invoice_id=invoice_id,
            amount=Money(amount=Decimal("29.99"), currency="USD"),
        )

        assert payment.invoice_id == invoice_id
        assert payment.status == PaymentStatus.PENDING
        assert payment.amount.amount == Decimal("29.99")

    def test_payment_processing_flow(self) -> None:
        """Test payment processing flow."""
        payment = Payment.create(
            invoice_id=InvoiceId.generate(),
            amount=Money(amount=Decimal("29.99"), currency="USD"),
        )

        payment.mark_processing("pi_123456")
        assert payment.status == PaymentStatus.PROCESSING
        assert payment.external_id == "pi_123456"

        payment.mark_succeeded()
        assert payment.status == PaymentStatus.SUCCEEDED

    def test_payment_failure(self) -> None:
        """Test payment failure."""
        payment = Payment.create(
            invoice_id=InvoiceId.generate(),
            amount=Money(amount=Decimal("29.99"), currency="USD"),
        )

        payment.mark_failed("Card declined")
        assert payment.status == PaymentStatus.FAILED
        assert payment.failure_reason == "Card declined"

    def test_refund_succeeded_payment(self) -> None:
        """Test refunding a succeeded payment."""
        payment = Payment.create(
            invoice_id=InvoiceId.generate(),
            amount=Money(amount=Decimal("29.99"), currency="USD"),
        )
        payment.mark_processing("pi_123")
        payment.mark_succeeded()

        payment.refund()
        assert payment.status == PaymentStatus.REFUNDED

    def test_refund_non_succeeded_raises_error(self) -> None:
        """Test that refunding a non-succeeded payment raises error."""
        payment = Payment.create(
            invoice_id=InvoiceId.generate(),
            amount=Money(amount=Decimal("29.99"), currency="USD"),
        )

        with pytest.raises(InvalidOperationError, match="succeeded"):
            payment.refund()

