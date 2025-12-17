from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from src.domain.organization.entities import OrganizationId
from src.domain.shared.exceptions import InvalidOperationError
from src.domain.shared.value_objects import Money
from src.domain.subscription.entities import Plan, PlanId, Subscription, SubscriptionId
from src.domain.subscription.value_objects import BillingCycle, PlanTier, SubscriptionStatus


@pytest.fixture
def basic_plan() -> Plan:
    """Create a basic plan for testing."""
    return Plan(
        id=PlanId.generate(),
        name="Basic",
        tier=PlanTier.BASIC,
        price=Money(amount=Decimal("9.99"), currency="USD"),
        billing_cycle=BillingCycle.MONTHLY,
        features=["Feature 1", "Feature 2"],
    )


@pytest.fixture
def pro_plan() -> Plan:
    """Create a pro plan for testing."""
    return Plan(
        id=PlanId.generate(),
        name="Pro",
        tier=PlanTier.PRO,
        price=Money(amount=Decimal("29.99"), currency="USD"),
        billing_cycle=BillingCycle.MONTHLY,
        features=["Feature 1", "Feature 2", "Feature 3"],
    )


@pytest.fixture
def active_subscription(basic_plan: Plan) -> Subscription:
    """Create an active subscription for testing."""
    return Subscription(
        id=SubscriptionId.generate(),
        organization_id=OrganizationId.generate(),
        plan=basic_plan,
        status=SubscriptionStatus.ACTIVE,
        current_period_start=datetime.utcnow(),
        current_period_end=datetime.utcnow() + timedelta(days=30),
    )


class TestSubscriptionCreation:
    """Tests for subscription creation."""

    def test_create_subscription_returns_subscription_and_event(
        self, basic_plan: Plan
    ) -> None:
        """Test that creating a subscription returns both subscription and event."""
        org_id = OrganizationId.generate()
        subscription, event = Subscription.create(org_id, basic_plan)

        assert subscription.organization_id == org_id
        assert subscription.plan == basic_plan
        assert subscription.status == SubscriptionStatus.ACTIVE
        assert event.subscription_id == subscription.id.value
        assert event.plan_name == basic_plan.name

    def test_subscription_period_calculated_correctly(self, basic_plan: Plan) -> None:
        """Test that subscription period is calculated based on billing cycle."""
        subscription, _ = Subscription.create(OrganizationId.generate(), basic_plan)

        # Monthly billing should be ~30 days
        delta = subscription.current_period_end - subscription.current_period_start
        assert 28 <= delta.days <= 31


class TestSubscriptionCancellation:
    """Tests for subscription cancellation."""

    def test_cancel_active_subscription_succeeds(
        self, active_subscription: Subscription
    ) -> None:
        """Test that an active subscription can be cancelled."""
        event = active_subscription.cancel("No longer needed")

        assert active_subscription.status == SubscriptionStatus.CANCELLED
        assert active_subscription.cancelled_at is not None
        assert active_subscription.cancellation_reason == "No longer needed"
        assert event.reason == "No longer needed"

    def test_cancel_already_cancelled_raises_error(
        self, active_subscription: Subscription
    ) -> None:
        """Test that cancelling an already cancelled subscription raises error."""
        active_subscription.cancel("First cancellation")

        with pytest.raises(InvalidOperationError, match="already cancelled"):
            active_subscription.cancel("Second cancellation")

    def test_cancel_expired_subscription_raises_error(
        self, basic_plan: Plan
    ) -> None:
        """Test that cancelling an expired subscription raises error."""
        subscription = Subscription(
            id=SubscriptionId.generate(),
            organization_id=OrganizationId.generate(),
            plan=basic_plan,
            status=SubscriptionStatus.EXPIRED,
        )

        with pytest.raises(InvalidOperationError, match="expired"):
            subscription.cancel("Too late")


class TestSubscriptionUpgrade:
    """Tests for subscription upgrades."""

    def test_upgrade_to_higher_tier_succeeds(
        self, active_subscription: Subscription, pro_plan: Plan
    ) -> None:
        """Test that upgrading to a higher tier succeeds."""
        event = active_subscription.upgrade(pro_plan)

        assert active_subscription.plan == pro_plan
        assert event.old_plan_id != event.new_plan_id
        assert event.new_plan_id == pro_plan.id.value

    def test_upgrade_calculates_proration(
        self, active_subscription: Subscription, pro_plan: Plan
    ) -> None:
        """Test that upgrade calculates proration amount."""
        event = active_subscription.upgrade(pro_plan)

        # Proration should be positive (upgrading to more expensive plan)
        assert event.proration_amount.amount >= Decimal("0")

    def test_upgrade_inactive_subscription_raises_error(
        self, basic_plan: Plan, pro_plan: Plan
    ) -> None:
        """Test that upgrading an inactive subscription raises error."""
        subscription = Subscription(
            id=SubscriptionId.generate(),
            organization_id=OrganizationId.generate(),
            plan=basic_plan,
            status=SubscriptionStatus.CANCELLED,
        )

        with pytest.raises(InvalidOperationError, match="active"):
            subscription.upgrade(pro_plan)

    def test_downgrade_raises_error(
        self, pro_plan: Plan, basic_plan: Plan
    ) -> None:
        """Test that downgrading raises an error."""
        subscription = Subscription(
            id=SubscriptionId.generate(),
            organization_id=OrganizationId.generate(),
            plan=pro_plan,
            status=SubscriptionStatus.ACTIVE,
        )

        with pytest.raises(InvalidOperationError, match="Cannot upgrade"):
            subscription.upgrade(basic_plan)


class TestSubscriptionRenewal:
    """Tests for subscription renewal."""

    def test_renew_active_subscription_succeeds(
        self, active_subscription: Subscription
    ) -> None:
        """Test that renewing an active subscription succeeds."""
        old_period_end = active_subscription.current_period_end

        event = active_subscription.renew()

        assert active_subscription.current_period_start == old_period_end
        assert active_subscription.current_period_end > old_period_end
        assert event.new_period_start == old_period_end

    def test_renew_cancelled_subscription_raises_error(
        self, active_subscription: Subscription
    ) -> None:
        """Test that renewing a cancelled subscription raises error."""
        active_subscription.cancel("Cancelled")

        with pytest.raises(InvalidOperationError, match="cancelled"):
            active_subscription.renew()


class TestSubscriptionStatusTransitions:
    """Tests for subscription status transitions."""

    def test_mark_past_due_from_active(
        self, active_subscription: Subscription
    ) -> None:
        """Test marking an active subscription as past due."""
        active_subscription.mark_past_due()
        assert active_subscription.status == SubscriptionStatus.PAST_DUE

    def test_pause_active_subscription(
        self, active_subscription: Subscription
    ) -> None:
        """Test pausing an active subscription."""
        active_subscription.pause()
        assert active_subscription.status == SubscriptionStatus.PAUSED

    def test_resume_paused_subscription(
        self, active_subscription: Subscription
    ) -> None:
        """Test resuming a paused subscription."""
        active_subscription.pause()
        active_subscription.resume()
        assert active_subscription.status == SubscriptionStatus.ACTIVE

    def test_resume_non_paused_raises_error(
        self, active_subscription: Subscription
    ) -> None:
        """Test that resuming a non-paused subscription raises error."""
        with pytest.raises(InvalidOperationError, match="paused"):
            active_subscription.resume()

