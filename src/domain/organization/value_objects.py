from enum import Enum


class Role(str, Enum):
    """Organization member roles with hierarchical permissions."""

    OWNER = "owner"  # Full access, can delete organization
    ADMIN = "admin"  # Can manage members, subscriptions, billing
    BILLING = "billing"  # Can manage subscriptions and view invoices
    MEMBER = "member"  # Read-only access

    def has_permission(self, required_role: "Role") -> bool:
        """Check if this role has at least the permissions of the required role."""
        hierarchy = {
            Role.OWNER: 4,
            Role.ADMIN: 3,
            Role.BILLING: 2,
            Role.MEMBER: 1,
        }
        return hierarchy[self] >= hierarchy[required_role]


class MembershipStatus(str, Enum):
    """Status of organization membership."""

    ACTIVE = "active"
    INVITED = "invited"
    SUSPENDED = "suspended"

