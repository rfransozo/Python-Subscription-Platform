from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from src.domain.organization.value_objects import MembershipStatus, Role
from src.domain.shared.entity import Entity
from src.domain.shared.exceptions import InvalidOperationError, ValidationError
from src.domain.shared.value_objects import EntityId
from src.domain.user.entities import UserId


@dataclass(frozen=True)
class OrganizationId(EntityId):
    """Organization identifier."""

    @classmethod
    def generate(cls) -> "OrganizationId":
        return cls(value=uuid4())

    @classmethod
    def from_string(cls, value: str) -> "OrganizationId":
        return cls(value=UUID(value))


@dataclass
class Member:
    """Value object representing an organization member."""

    user_id: UserId
    role: Role
    status: MembershipStatus
    joined_at: datetime

    @classmethod
    def create(cls, user_id: UserId, role: Role) -> "Member":
        return cls(
            user_id=user_id,
            role=role,
            status=MembershipStatus.ACTIVE,
            joined_at=datetime.utcnow(),
        )

    @classmethod
    def invite(cls, user_id: UserId, role: Role) -> "Member":
        return cls(
            user_id=user_id,
            role=role,
            status=MembershipStatus.INVITED,
            joined_at=datetime.utcnow(),
        )

    def activate(self) -> "Member":
        """Accept invitation and become active member."""
        return Member(
            user_id=self.user_id,
            role=self.role,
            status=MembershipStatus.ACTIVE,
            joined_at=self.joined_at,
        )

    def change_role(self, new_role: Role) -> "Member":
        """Change member's role."""
        return Member(
            user_id=self.user_id,
            role=new_role,
            status=self.status,
            joined_at=self.joined_at,
        )


class Organization(Entity[OrganizationId]):
    """Organization aggregate - the multi-tenancy boundary."""

    def __init__(
        self,
        id: OrganizationId,
        name: str,
        owner_id: UserId,
        members: list[Member] | None = None,
        is_active: bool = True,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
    ) -> None:
        super().__init__(id, created_at, updated_at)
        self._name = name
        self._owner_id = owner_id
        self._members = members or []
        self._is_active = is_active

        # Ensure owner is always a member with OWNER role
        if not any(m.user_id == owner_id for m in self._members):
            self._members.append(Member.create(owner_id, Role.OWNER))

    @property
    def name(self) -> str:
        return self._name

    @property
    def owner_id(self) -> UserId:
        return self._owner_id

    @property
    def members(self) -> list[Member]:
        return self._members.copy()

    @property
    def is_active(self) -> bool:
        return self._is_active

    def get_member(self, user_id: UserId) -> Member | None:
        """Get member by user ID."""
        for member in self._members:
            if member.user_id == user_id:
                return member
        return None

    def is_member(self, user_id: UserId) -> bool:
        """Check if user is a member of this organization."""
        return any(m.user_id == user_id and m.status == MembershipStatus.ACTIVE for m in self._members)

    def get_member_role(self, user_id: UserId) -> Role | None:
        """Get the role of a member."""
        member = self.get_member(user_id)
        return member.role if member and member.status == MembershipStatus.ACTIVE else None

    def add_member(self, user_id: UserId, role: Role, invited: bool = False) -> Member:
        """Add a new member to the organization."""
        if self.get_member(user_id) is not None:
            raise ValidationError(f"User {user_id} is already a member")

        if role == Role.OWNER:
            raise ValidationError("Cannot add another owner")

        member = Member.invite(user_id, role) if invited else Member.create(user_id, role)
        self._members.append(member)
        self._touch()
        return member

    def remove_member(self, user_id: UserId) -> None:
        """Remove a member from the organization."""
        if user_id == self._owner_id:
            raise InvalidOperationError("Cannot remove the owner")

        member = self.get_member(user_id)
        if member is None:
            raise ValidationError(f"User {user_id} is not a member")

        self._members = [m for m in self._members if m.user_id != user_id]
        self._touch()

    def change_member_role(self, user_id: UserId, new_role: Role) -> Member:
        """Change a member's role."""
        if user_id == self._owner_id:
            raise InvalidOperationError("Cannot change owner's role")

        if new_role == Role.OWNER:
            raise ValidationError("Cannot assign owner role")

        member = self.get_member(user_id)
        if member is None:
            raise ValidationError(f"User {user_id} is not a member")

        updated_member = member.change_role(new_role)
        self._members = [m if m.user_id != user_id else updated_member for m in self._members]
        self._touch()
        return updated_member

    def transfer_ownership(self, new_owner_id: UserId) -> None:
        """Transfer organization ownership to another member."""
        new_owner = self.get_member(new_owner_id)
        if new_owner is None:
            raise ValidationError(f"User {new_owner_id} is not a member")

        if new_owner.status != MembershipStatus.ACTIVE:
            raise ValidationError("New owner must be an active member")

        # Demote current owner to admin
        old_owner = self.get_member(self._owner_id)
        if old_owner:
            demoted = old_owner.change_role(Role.ADMIN)
            self._members = [m if m.user_id != self._owner_id else demoted for m in self._members]

        # Promote new owner
        promoted = new_owner.change_role(Role.OWNER)
        self._members = [m if m.user_id != new_owner_id else promoted for m in self._members]

        self._owner_id = new_owner_id
        self._touch()

    def update_name(self, name: str) -> None:
        """Update organization name."""
        if not name or len(name) < 2:
            raise ValidationError("Organization name must be at least 2 characters")
        self._name = name
        self._touch()

    def deactivate(self) -> None:
        """Deactivate the organization."""
        self._is_active = False
        self._touch()

