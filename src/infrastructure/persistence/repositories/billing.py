from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.domain.billing.entities import Invoice, InvoiceId, LineItem, Payment, PaymentId
from src.domain.billing.repository import InvoiceRepository, PaymentRepository
from src.domain.billing.value_objects import IdempotencyKey, InvoiceStatus
from src.domain.organization.entities import OrganizationId
from src.domain.shared.value_objects import Money
from src.domain.subscription.entities import SubscriptionId
from src.infrastructure.persistence.models import InvoiceModel, LineItemModel, PaymentModel


class SQLAlchemyInvoiceRepository(InvoiceRepository):
    """SQLAlchemy implementation of InvoiceRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _line_item_to_entity(self, model: LineItemModel) -> LineItem:
        """Convert line item model to domain value object."""
        return LineItem(
            description=model.description,
            quantity=model.quantity,
            unit_price=Money(amount=model.unit_price_amount, currency=model.unit_price_currency),
            period_start=model.period_start,
            period_end=model.period_end,
        )

    def _to_entity(self, model: InvoiceModel) -> Invoice:
        """Convert SQLAlchemy model to domain entity."""
        line_items = [self._line_item_to_entity(li) for li in model.line_items]
        
        idempotency_key = None
        if model.idempotency_key and model.idempotency_key_expires_at:
            idempotency_key = IdempotencyKey(
                value=model.idempotency_key,
                created_at=model.created_at,
                expires_at=model.idempotency_key_expires_at,
            )

        return Invoice(
            id=InvoiceId(value=model.id),
            subscription_id=SubscriptionId(value=model.subscription_id),
            organization_id=OrganizationId(value=model.organization_id),
            line_items=line_items,
            status=model.status,
            idempotency_key=idempotency_key,
            due_date=model.due_date,
            paid_at=model.paid_at,
            invoice_number=model.invoice_number,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def get_by_id(self, invoice_id: InvoiceId) -> Invoice | None:
        """Get invoice by ID."""
        result = await self._session.execute(
            select(InvoiceModel)
            .options(selectinload(InvoiceModel.line_items))
            .where(InvoiceModel.id == invoice_id.value)
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def save(self, invoice: Invoice) -> Invoice:
        """Save invoice (create or update)."""
        existing = await self._session.get(
            InvoiceModel,
            invoice.id.value,
            options=[selectinload(InvoiceModel.line_items)],
        )

        if existing:
            existing.status = invoice.status
            existing.due_date = invoice.due_date
            existing.paid_at = invoice.paid_at
            existing.invoice_number = invoice.invoice_number
            existing.updated_at = invoice.updated_at
            
            if invoice.idempotency_key:
                existing.idempotency_key = invoice.idempotency_key.value
                existing.idempotency_key_expires_at = invoice.idempotency_key.expires_at

            # Sync line items
            existing.line_items.clear()
            for li in invoice.line_items:
                existing.line_items.append(
                    LineItemModel(
                        invoice_id=invoice.id.value,
                        description=li.description,
                        quantity=li.quantity,
                        unit_price_amount=li.unit_price.amount,
                        unit_price_currency=li.unit_price.currency,
                        period_start=li.period_start,
                        period_end=li.period_end,
                    )
                )

            await self._session.flush()
            return self._to_entity(existing)
        else:
            model = InvoiceModel(
                id=invoice.id.value,
                subscription_id=invoice.subscription_id.value,
                organization_id=invoice.organization_id.value,
                status=invoice.status,
                idempotency_key=invoice.idempotency_key.value if invoice.idempotency_key else None,
                idempotency_key_expires_at=(
                    invoice.idempotency_key.expires_at if invoice.idempotency_key else None
                ),
                due_date=invoice.due_date,
                paid_at=invoice.paid_at,
                invoice_number=invoice.invoice_number,
                created_at=invoice.created_at,
                updated_at=invoice.updated_at,
            )
            model.line_items = [
                LineItemModel(
                    invoice_id=invoice.id.value,
                    description=li.description,
                    quantity=li.quantity,
                    unit_price_amount=li.unit_price.amount,
                    unit_price_currency=li.unit_price.currency,
                    period_start=li.period_start,
                    period_end=li.period_end,
                )
                for li in invoice.line_items
            ]
            self._session.add(model)
            await self._session.flush()
            return self._to_entity(model)

    async def delete(self, invoice_id: InvoiceId) -> None:
        """Delete invoice by ID."""
        result = await self._session.execute(
            select(InvoiceModel).where(InvoiceModel.id == invoice_id.value)
        )
        model = result.scalar_one_or_none()
        if model:
            await self._session.delete(model)
            await self._session.flush()

    async def list_by_organization(
        self,
        organization_id: OrganizationId,
        status: InvoiceStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Invoice]:
        """List invoices for an organization."""
        query = (
            select(InvoiceModel)
            .options(selectinload(InvoiceModel.line_items))
            .where(InvoiceModel.organization_id == organization_id.value)
        )
        if status:
            query = query.where(InvoiceModel.status == status)

        query = query.order_by(InvoiceModel.created_at.desc()).offset(offset).limit(limit)

        result = await self._session.execute(query)
        models = result.scalars().all()
        return [self._to_entity(m) for m in models]

    async def list_by_subscription(
        self,
        subscription_id: SubscriptionId,
        status: InvoiceStatus | None = None,
    ) -> list[Invoice]:
        """List invoices for a subscription."""
        query = (
            select(InvoiceModel)
            .options(selectinload(InvoiceModel.line_items))
            .where(InvoiceModel.subscription_id == subscription_id.value)
        )
        if status:
            query = query.where(InvoiceModel.status == status)

        query = query.order_by(InvoiceModel.created_at.desc())

        result = await self._session.execute(query)
        models = result.scalars().all()
        return [self._to_entity(m) for m in models]

    async def get_by_idempotency_key(self, key: IdempotencyKey) -> Invoice | None:
        """Get invoice by idempotency key."""
        result = await self._session.execute(
            select(InvoiceModel)
            .options(selectinload(InvoiceModel.line_items))
            .where(
                InvoiceModel.idempotency_key == key.value,
                InvoiceModel.idempotency_key_expires_at > datetime.utcnow(),
            )
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_next_invoice_number(self) -> str:
        """Generate the next invoice number."""
        result = await self._session.execute(
            select(func.count(InvoiceModel.id))
        )
        count = result.scalar() or 0
        year = datetime.utcnow().year
        return f"INV-{year}-{count + 1:06d}"


class SQLAlchemyPaymentRepository(PaymentRepository):
    """SQLAlchemy implementation of PaymentRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_entity(self, model: PaymentModel) -> Payment:
        """Convert SQLAlchemy model to domain entity."""
        return Payment(
            id=PaymentId(value=model.id),
            invoice_id=InvoiceId(value=model.invoice_id),
            amount=Money(amount=model.amount, currency=model.currency),
            status=model.status,
            external_id=model.external_id,
            failure_reason=model.failure_reason,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def get_by_id(self, payment_id: PaymentId) -> Payment | None:
        """Get payment by ID."""
        result = await self._session.execute(
            select(PaymentModel).where(PaymentModel.id == payment_id.value)
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def save(self, payment: Payment) -> Payment:
        """Save payment (create or update)."""
        existing = await self._session.get(PaymentModel, payment.id.value)

        if existing:
            existing.status = payment.status
            existing.external_id = payment.external_id
            existing.failure_reason = payment.failure_reason
            existing.updated_at = payment.updated_at
            await self._session.flush()
            return self._to_entity(existing)
        else:
            model = PaymentModel(
                id=payment.id.value,
                invoice_id=payment.invoice_id.value,
                amount=payment.amount.amount,
                currency=payment.amount.currency,
                status=payment.status,
                external_id=payment.external_id,
                failure_reason=payment.failure_reason,
                created_at=payment.created_at,
                updated_at=payment.updated_at,
            )
            self._session.add(model)
            await self._session.flush()
            return self._to_entity(model)

    async def list_by_invoice(self, invoice_id: InvoiceId) -> list[Payment]:
        """List payments for an invoice."""
        result = await self._session.execute(
            select(PaymentModel)
            .where(PaymentModel.invoice_id == invoice_id.value)
            .order_by(PaymentModel.created_at.desc())
        )
        models = result.scalars().all()
        return [self._to_entity(m) for m in models]

    async def get_by_external_id(self, external_id: str) -> Payment | None:
        """Get payment by external provider ID."""
        result = await self._session.execute(
            select(PaymentModel).where(PaymentModel.external_id == external_id)
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

