import hashlib
import hmac
import json
import time
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel

from src.config.settings import get_settings


class StripeEventType(str, Enum):
    """Stripe webhook event types we handle."""

    INVOICE_PAID = "invoice.paid"
    INVOICE_PAYMENT_FAILED = "invoice.payment_failed"
    SUBSCRIPTION_UPDATED = "customer.subscription.updated"
    SUBSCRIPTION_DELETED = "customer.subscription.deleted"


class StripeEvent(BaseModel):
    """Stripe webhook event structure."""

    id: str
    type: str
    created: int
    data: dict[str, Any]

    @classmethod
    def create(cls, event_type: StripeEventType, data: dict[str, Any]) -> "StripeEvent":
        """Create a new Stripe event."""
        return cls(
            id=f"evt_{uuid4().hex[:24]}",
            type=event_type.value,
            created=int(time.time()),
            data={"object": data},
        )


class MockStripeClient:
    """Mock Stripe client for development and testing."""

    def __init__(self) -> None:
        self._settings = get_settings()

    def create_signature(self, payload: str, timestamp: int | None = None) -> str:
        """Create a Stripe webhook signature."""
        timestamp = timestamp or int(time.time())
        signed_payload = f"{timestamp}.{payload}"
        
        signature = hmac.new(
            self._settings.stripe_webhook_secret.encode("utf-8"),
            signed_payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        
        return f"t={timestamp},v1={signature}"

    def verify_signature(self, payload: str, signature: str) -> bool:
        """Verify a Stripe webhook signature."""
        try:
            parts = dict(part.split("=") for part in signature.split(","))
            timestamp = int(parts["t"])
            expected_sig = parts["v1"]
            
            # Check timestamp is not too old (5 minutes tolerance)
            if abs(time.time() - timestamp) > 300:
                return False
            
            signed_payload = f"{timestamp}.{payload}"
            computed_sig = hmac.new(
                self._settings.stripe_webhook_secret.encode("utf-8"),
                signed_payload.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            
            return hmac.compare_digest(computed_sig, expected_sig)
        except (KeyError, ValueError):
            return False

    def parse_event(self, payload: str, signature: str) -> StripeEvent | None:
        """Parse and verify a Stripe webhook event."""
        if not self.verify_signature(payload, signature):
            return None
        
        try:
            data = json.loads(payload)
            return StripeEvent(**data)
        except (json.JSONDecodeError, ValueError):
            return None

    # Mock methods for simulating Stripe operations

    def create_customer(self, email: str, name: str) -> dict[str, Any]:
        """Mock creating a Stripe customer."""
        return {
            "id": f"cus_{uuid4().hex[:14]}",
            "email": email,
            "name": name,
            "created": int(time.time()),
        }

    def create_subscription(
        self,
        customer_id: str,
        price_id: str,
    ) -> dict[str, Any]:
        """Mock creating a Stripe subscription."""
        return {
            "id": f"sub_{uuid4().hex[:14]}",
            "customer": customer_id,
            "items": {
                "data": [{"price": {"id": price_id}}]
            },
            "status": "active",
            "current_period_start": int(time.time()),
            "current_period_end": int(time.time()) + 30 * 24 * 60 * 60,
            "created": int(time.time()),
        }

    def create_invoice(
        self,
        customer_id: str,
        subscription_id: str,
        amount: int,
        currency: str = "usd",
    ) -> dict[str, Any]:
        """Mock creating a Stripe invoice."""
        return {
            "id": f"in_{uuid4().hex[:14]}",
            "customer": customer_id,
            "subscription": subscription_id,
            "amount_due": amount,
            "currency": currency,
            "status": "open",
            "created": int(time.time()),
        }

    def create_payment_intent(
        self,
        amount: int,
        currency: str = "usd",
    ) -> dict[str, Any]:
        """Mock creating a Stripe payment intent."""
        return {
            "id": f"pi_{uuid4().hex[:14]}",
            "amount": amount,
            "currency": currency,
            "status": "succeeded",
            "created": int(time.time()),
        }

    # Methods to generate test webhook events

    def generate_invoice_paid_event(
        self,
        invoice_id: str,
        subscription_id: str,
        amount: int,
    ) -> tuple[str, str]:
        """Generate a mock invoice.paid webhook event with signature."""
        event = StripeEvent.create(
            StripeEventType.INVOICE_PAID,
            {
                "id": invoice_id,
                "subscription": subscription_id,
                "amount_paid": amount,
                "status": "paid",
                "paid": True,
            },
        )
        payload = event.model_dump_json()
        signature = self.create_signature(payload)
        return payload, signature

    def generate_payment_failed_event(
        self,
        invoice_id: str,
        subscription_id: str,
        failure_message: str,
    ) -> tuple[str, str]:
        """Generate a mock invoice.payment_failed webhook event with signature."""
        event = StripeEvent.create(
            StripeEventType.INVOICE_PAYMENT_FAILED,
            {
                "id": invoice_id,
                "subscription": subscription_id,
                "status": "open",
                "last_payment_error": {"message": failure_message},
            },
        )
        payload = event.model_dump_json()
        signature = self.create_signature(payload)
        return payload, signature

    def generate_subscription_updated_event(
        self,
        subscription_id: str,
        status: str,
    ) -> tuple[str, str]:
        """Generate a mock customer.subscription.updated webhook event with signature."""
        event = StripeEvent.create(
            StripeEventType.SUBSCRIPTION_UPDATED,
            {
                "id": subscription_id,
                "status": status,
            },
        )
        payload = event.model_dump_json()
        signature = self.create_signature(payload)
        return payload, signature

    def generate_subscription_deleted_event(
        self,
        subscription_id: str,
    ) -> tuple[str, str]:
        """Generate a mock customer.subscription.deleted webhook event with signature."""
        event = StripeEvent.create(
            StripeEventType.SUBSCRIPTION_DELETED,
            {
                "id": subscription_id,
                "status": "canceled",
            },
        )
        payload = event.model_dump_json()
        signature = self.create_signature(payload)
        return payload, signature

