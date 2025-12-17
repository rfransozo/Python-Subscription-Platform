import pytest

from src.domain.organization.entities import Member, Organization, OrganizationId
from src.domain.organization.value_objects import MembershipStatus, Role
from src.domain.shared.exceptions import InvalidOperationError, ValidationError
from src.domain.user.entities import UserId


@pytest.fixture
def owner_id() -> UserId:
    """Create an owner user ID."""
    return UserId.generate()


@pytest.fixture
def organization(owner_id: UserId) -> Organization:
    """Create an organization for testing."""
    return Organization(
        id=OrganizationId.generate(),
        name="Test Organization",
        owner_id=owner_id,
    )


class TestOrganizationCreation:
    """Tests for organization creation."""

    def test_create_organization_adds_owner_as_member(self, owner_id: UserId) -> None:
        """Test that creating an organization adds owner as a member."""
        org = Organization(
            id=OrganizationId.generate(),
            name="Test Org",
            owner_id=owner_id,
        )

        assert len(org.members) == 1
        assert org.members[0].user_id == owner_id
        assert org.members[0].role == Role.OWNER

    def test_organization_owner_is_member(self, organization: Organization) -> None:
        """Test that the owner is a member of the organization."""
        assert organization.is_member(organization.owner_id)

    def test_organization_owner_has_owner_role(
        self, organization: Organization
    ) -> None:
        """Test that the owner has the OWNER role."""
        role = organization.get_member_role(organization.owner_id)
        assert role == Role.OWNER


class TestMemberManagement:
    """Tests for member management."""

    def test_add_member_succeeds(self, organization: Organization) -> None:
        """Test adding a new member."""
        new_user_id = UserId.generate()
        member = organization.add_member(new_user_id, Role.MEMBER)

        assert member.user_id == new_user_id
        assert member.role == Role.MEMBER
        assert member.status == MembershipStatus.ACTIVE
        assert organization.is_member(new_user_id)

    def test_add_member_with_invitation(self, organization: Organization) -> None:
        """Test adding a member with invitation status."""
        new_user_id = UserId.generate()
        member = organization.add_member(new_user_id, Role.MEMBER, invited=True)

        assert member.status == MembershipStatus.INVITED
        # Invited members are not considered active members
        assert not organization.is_member(new_user_id)

    def test_add_duplicate_member_raises_error(
        self, organization: Organization
    ) -> None:
        """Test that adding a duplicate member raises error."""
        new_user_id = UserId.generate()
        organization.add_member(new_user_id, Role.MEMBER)

        with pytest.raises(ValidationError, match="already a member"):
            organization.add_member(new_user_id, Role.ADMIN)

    def test_add_owner_role_raises_error(self, organization: Organization) -> None:
        """Test that adding a member with OWNER role raises error."""
        new_user_id = UserId.generate()

        with pytest.raises(ValidationError, match="owner"):
            organization.add_member(new_user_id, Role.OWNER)

    def test_remove_member_succeeds(self, organization: Organization) -> None:
        """Test removing a member."""
        new_user_id = UserId.generate()
        organization.add_member(new_user_id, Role.MEMBER)
        organization.remove_member(new_user_id)

        assert not organization.is_member(new_user_id)

    def test_remove_owner_raises_error(self, organization: Organization) -> None:
        """Test that removing the owner raises error."""
        with pytest.raises(InvalidOperationError, match="owner"):
            organization.remove_member(organization.owner_id)

    def test_remove_non_member_raises_error(self, organization: Organization) -> None:
        """Test that removing a non-member raises error."""
        non_member_id = UserId.generate()

        with pytest.raises(ValidationError, match="not a member"):
            organization.remove_member(non_member_id)


class TestRoleManagement:
    """Tests for role management."""

    def test_change_member_role_succeeds(self, organization: Organization) -> None:
        """Test changing a member's role."""
        new_user_id = UserId.generate()
        organization.add_member(new_user_id, Role.MEMBER)
        updated_member = organization.change_member_role(new_user_id, Role.ADMIN)

        assert updated_member.role == Role.ADMIN
        assert organization.get_member_role(new_user_id) == Role.ADMIN

    def test_change_owner_role_raises_error(self, organization: Organization) -> None:
        """Test that changing owner's role raises error."""
        with pytest.raises(InvalidOperationError, match="owner"):
            organization.change_member_role(organization.owner_id, Role.ADMIN)

    def test_assign_owner_role_raises_error(self, organization: Organization) -> None:
        """Test that assigning OWNER role raises error."""
        new_user_id = UserId.generate()
        organization.add_member(new_user_id, Role.MEMBER)

        with pytest.raises(ValidationError, match="owner"):
            organization.change_member_role(new_user_id, Role.OWNER)


class TestOwnershipTransfer:
    """Tests for ownership transfer."""

    def test_transfer_ownership_succeeds(self, organization: Organization) -> None:
        """Test transferring ownership."""
        new_owner_id = UserId.generate()
        organization.add_member(new_owner_id, Role.ADMIN)
        old_owner_id = organization.owner_id

        organization.transfer_ownership(new_owner_id)

        assert organization.owner_id == new_owner_id
        assert organization.get_member_role(new_owner_id) == Role.OWNER
        assert organization.get_member_role(old_owner_id) == Role.ADMIN

    def test_transfer_to_non_member_raises_error(
        self, organization: Organization
    ) -> None:
        """Test that transferring to non-member raises error."""
        non_member_id = UserId.generate()

        with pytest.raises(ValidationError, match="not a member"):
            organization.transfer_ownership(non_member_id)

    def test_transfer_to_invited_member_raises_error(
        self, organization: Organization
    ) -> None:
        """Test that transferring to invited member raises error."""
        invited_id = UserId.generate()
        organization.add_member(invited_id, Role.ADMIN, invited=True)

        with pytest.raises(ValidationError, match="active member"):
            organization.transfer_ownership(invited_id)


class TestRolePermissions:
    """Tests for role permission checks."""

    def test_owner_has_all_permissions(self) -> None:
        """Test that OWNER has all permissions."""
        assert Role.OWNER.has_permission(Role.OWNER)
        assert Role.OWNER.has_permission(Role.ADMIN)
        assert Role.OWNER.has_permission(Role.BILLING)
        assert Role.OWNER.has_permission(Role.MEMBER)

    def test_admin_has_lower_permissions(self) -> None:
        """Test that ADMIN has lower permissions but not OWNER."""
        assert not Role.ADMIN.has_permission(Role.OWNER)
        assert Role.ADMIN.has_permission(Role.ADMIN)
        assert Role.ADMIN.has_permission(Role.BILLING)
        assert Role.ADMIN.has_permission(Role.MEMBER)

    def test_member_has_only_member_permission(self) -> None:
        """Test that MEMBER only has MEMBER permission."""
        assert not Role.MEMBER.has_permission(Role.OWNER)
        assert not Role.MEMBER.has_permission(Role.ADMIN)
        assert not Role.MEMBER.has_permission(Role.BILLING)
        assert Role.MEMBER.has_permission(Role.MEMBER)

