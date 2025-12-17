from uuid import UUID

from pydantic import BaseModel, Field

from src.domain.organization.value_objects import Role


class CreateOrganizationCommand(BaseModel):
    """Command to create a new organization."""

    name: str = Field(..., min_length=2, max_length=255)
    owner_id: UUID


class AddMemberCommand(BaseModel):
    """Command to add a member to an organization."""

    organization_id: UUID
    user_id: UUID
    role: Role
    invited: bool = False


class RemoveMemberCommand(BaseModel):
    """Command to remove a member from an organization."""

    organization_id: UUID
    user_id: UUID


class ChangeMemberRoleCommand(BaseModel):
    """Command to change a member's role."""

    organization_id: UUID
    user_id: UUID
    new_role: Role

