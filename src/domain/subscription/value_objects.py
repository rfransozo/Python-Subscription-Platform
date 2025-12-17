from enum import Enum


class SubscriptionStatus(str, Enum):
    """Status of a subscription."""

    ACTIVE = "active"  # Currently active and paid
    PAUSED = "paused"  # Temporarily paused by user
    PAST_DUE = "past_due"  # Payment failed, grace period
    CANCELLED = "cancelled"  # Cancelled, will end at period end
    EXPIRED = "expired"  # Subscription has ended

    def can_transition_to(self, new_status: "SubscriptionStatus") -> bool:
        """Check if transition to new status is valid."""
        valid_transitions = {
            SubscriptionStatus.ACTIVE: {
                SubscriptionStatus.PAUSED,
                SubscriptionStatus.PAST_DUE,
                SubscriptionStatus.CANCELLED,
            },
            SubscriptionStatus.PAUSED: {
                SubscriptionStatus.ACTIVE,
                SubscriptionStatus.CANCELLED,
            },
            SubscriptionStatus.PAST_DUE: {
                SubscriptionStatus.ACTIVE,
                SubscriptionStatus.CANCELLED,
                SubscriptionStatus.EXPIRED,
            },
            SubscriptionStatus.CANCELLED: {
                SubscriptionStatus.EXPIRED,
            },
            SubscriptionStatus.EXPIRED: set(),  # Terminal state
        }
        return new_status in valid_transitions.get(self, set())


class BillingCycle(str, Enum):
    """Billing cycle frequency."""

    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"

    @property
    def months(self) -> int:
        """Return number of months in the billing cycle."""
        return {
            BillingCycle.MONTHLY: 1,
            BillingCycle.QUARTERLY: 3,
            BillingCycle.YEARLY: 12,
        }[self]


class PlanTier(str, Enum):
    """Subscription plan tiers."""

    FREE = "free"
    BASIC = "basic"
    PRO = "pro"
    ENTERPRISE = "enterprise"

    @property
    def level(self) -> int:
        """Return tier level for comparison."""
        return {
            PlanTier.FREE: 0,
            PlanTier.BASIC: 1,
            PlanTier.PRO: 2,
            PlanTier.ENTERPRISE: 3,
        }[self]

    def is_upgrade_to(self, other: "PlanTier") -> bool:
        """Check if transitioning to other tier is an upgrade."""
        return other.level > self.level

    def is_downgrade_to(self, other: "PlanTier") -> bool:
        """Check if transitioning to other tier is a downgrade."""
        return other.level < self.level

