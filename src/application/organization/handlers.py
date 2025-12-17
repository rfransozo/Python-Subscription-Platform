from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from src.application.organization.commands import (
    AddMemberCommand,
    ChangeMemberRoleCommand,
    CreateOrganizationCommand,
    RemoveMemberCommand,
)
from src.application.organization.queries import GetOrganizationQuery, ListUserOrganizationsQuery
from src.application.shared.exceptions import NotFoundError, ValidationError
from src.domain.organization.entities import Organization, OrganizationId
from src.domain.organization.value_objects import MembershipStatus, Role
from src.domain.user.entities import UserId
from src.infrastructure.persistence.unit_of_work import SQLAlchemyUnitOfWork


class MemberResponse(BaseModel):
    """Response for organization member."""

    user_id: str
    role: str
    status: str
    joined_at: datetime


class OrganizationResponse(BaseModel):
    """Response for organization."""

    id: str
    name: str
    owner_id: str
    is_active: bool
    members: list[MemberResponse]
    created_at: datetime
    updated_at: datetime


class OrganizationHandler:
    """Handler for organization use cases."""

    def __init__(self, uow: SQLAlchemyUnitOfWork) -> None:
        self._uow = uow

    def _to_response(self, org: Organization) -> OrganizationResponse:
        """Convert organization entity to response."""
        return OrganizationResponse(
            id=str(org.id.value),
            name=org.name,
            owner_id=str(org.owner_id.value),
            is_active=org.is_active,
            members=[
                MemberResponse(
                    user_id=str(m.user_id.value),
                    role=m.role.value,
                    status=m.status.value,
                    joined_at=m.joined_at,
                )
                for m in org.members
            ],
            created_at=org.created_at,
            updated_at=org.updated_at,
        )

    async def create(self, command: CreateOrganizationCommand) -> OrganizationResponse:
        """Create a new organization."""
        # Verify owner exists
        owner = await self._uow.users.get_by_id(UserId(value=command.owner_id))
        if owner is None:
            raise NotFoundError(f"User {command.owner_id} not found")

        organization = Organization(
            id=OrganizationId.generate(),
            name=command.name,
            owner_id=UserId(value=command.owner_id),
        )

        await self._uow.organizations.save(organization)
        await self._uow.commit()

        return self._to_response(organization)

    async def get(self, query: GetOrganizationQuery) -> OrganizationResponse:
        """Get organization by ID."""
        organization = await self._uow.organizations.get_by_id(
            OrganizationId(value=query.organization_id)
        )

        if organization is None:
            raise NotFoundError(f"Organization {query.organization_id} not found")

        return self._to_response(organization)

    async def list_by_user(self, query: ListUserOrganizationsQuery) -> list[OrganizationResponse]:
        """List organizations for a user."""
        organizations = await self._uow.organizations.list_by_user(
            UserId(value=query.user_id)
        )
        return [self._to_response(org) for org in organizations]

    async def add_member(self, command: AddMemberCommand) -> OrganizationResponse:
        """Add a member to an organization."""
        organization = await self._uow.organizations.get_by_id(
            OrganizationId(value=command.organization_id)
        )

        if organization is None:
            raise NotFoundError(f"Organization {command.organization_id} not found")

        # Verify user exists
        user = await self._uow.users.get_by_id(UserId(value=command.user_id))
        if user is None:
            raise NotFoundError(f"User {command.user_id} not found")

        try:
            organization.add_member(
                UserId(value=command.user_id),
                command.role,
                invited=command.invited,
            )
        except Exception as e:
            raise ValidationError(str(e)) from e

        await self._uow.organizations.save(organization)
        await self._uow.commit()

        return self._to_response(organization)

    async def remove_member(self, command: RemoveMemberCommand) -> OrganizationResponse:
        """Remove a member from an organization."""
        organization = await self._uow.organizations.get_by_id(
            OrganizationId(value=command.organization_id)
        )

        if organization is None:
            raise NotFoundError(f"Organization {command.organization_id} not found")

        try:
            organization.remove_member(UserId(value=command.user_id))
        except Exception as e:
            raise ValidationError(str(e)) from e

        await self._uow.organizations.save(organization)
        await self._uow.commit()

        return self._to_response(organization)

    async def change_member_role(self, command: ChangeMemberRoleCommand) -> OrganizationResponse:
        """Change a member's role."""
        organization = await self._uow.organizations.get_by_id(
            OrganizationId(value=command.organization_id)
        )

        if organization is None:
            raise NotFoundError(f"Organization {command.organization_id} not found")

        try:
            organization.change_member_role(UserId(value=command.user_id), command.new_role)
        except Exception as e:
            raise ValidationError(str(e)) from e

        await self._uow.organizations.save(organization)
        await self._uow.commit()

        return self._to_response(organization)

