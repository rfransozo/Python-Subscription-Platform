from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from src.application.organization.commands import (
    AddMemberCommand,
    ChangeMemberRoleCommand,
    CreateOrganizationCommand,
    RemoveMemberCommand,
)
from src.application.organization.handlers import OrganizationHandler, OrganizationResponse
from src.application.organization.queries import GetOrganizationQuery, ListUserOrganizationsQuery
from src.domain.organization.value_objects import Role
from src.domain.user.entities import User
from src.infrastructure.api.dependencies import get_organization_handler
from src.infrastructure.auth.permissions import (
    get_current_active_user,
    require_org_membership,
    require_role,
)

router = APIRouter()


class CreateOrganizationRequest(BaseModel):
    """Request body for creating an organization."""

    name: str = Field(..., min_length=2, max_length=255)


class AddMemberRequest(BaseModel):
    """Request body for adding a member."""

    user_id: UUID
    role: Role
    invited: bool = False


class ChangeMemberRoleRequest(BaseModel):
    """Request body for changing a member's role."""

    role: Role


@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create organization",
)
async def create_organization(
    request: CreateOrganizationRequest,
    current_user: Annotated[User, Depends(get_current_active_user)],
    handler: Annotated[OrganizationHandler, Depends(get_organization_handler)],
) -> OrganizationResponse:
    """Create a new organization. The current user becomes the owner."""
    command = CreateOrganizationCommand(
        name=request.name,
        owner_id=current_user.id.value,
    )
    return await handler.create(command)


@router.get(
    "",
    response_model=list[OrganizationResponse],
    summary="List my organizations",
)
async def list_my_organizations(
    current_user: Annotated[User, Depends(get_current_active_user)],
    handler: Annotated[OrganizationHandler, Depends(get_organization_handler)],
) -> list[OrganizationResponse]:
    """List all organizations the current user is a member of."""
    query = ListUserOrganizationsQuery(user_id=current_user.id.value)
    return await handler.list_by_user(query)


@router.get(
    "/{organization_id}",
    response_model=OrganizationResponse,
    summary="Get organization",
)
async def get_organization(
    organization_id: UUID,
    _: Annotated[User, Depends(require_org_membership)],
    handler: Annotated[OrganizationHandler, Depends(get_organization_handler)],
) -> OrganizationResponse:
    """Get organization details. Requires membership."""
    query = GetOrganizationQuery(organization_id=organization_id)
    return await handler.get(query)


@router.post(
    "/{organization_id}/members",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add member",
)
async def add_member(
    organization_id: UUID,
    request: AddMemberRequest,
    _: Annotated[User, Depends(require_role(Role.ADMIN))],
    handler: Annotated[OrganizationHandler, Depends(get_organization_handler)],
) -> OrganizationResponse:
    """Add a member to the organization. Requires Admin role."""
    command = AddMemberCommand(
        organization_id=organization_id,
        user_id=request.user_id,
        role=request.role,
        invited=request.invited,
    )
    return await handler.add_member(command)


@router.delete(
    "/{organization_id}/members/{user_id}",
    response_model=OrganizationResponse,
    summary="Remove member",
)
async def remove_member(
    organization_id: UUID,
    user_id: UUID,
    _: Annotated[User, Depends(require_role(Role.ADMIN))],
    handler: Annotated[OrganizationHandler, Depends(get_organization_handler)],
) -> OrganizationResponse:
    """Remove a member from the organization. Requires Admin role."""
    command = RemoveMemberCommand(
        organization_id=organization_id,
        user_id=user_id,
    )
    return await handler.remove_member(command)


@router.patch(
    "/{organization_id}/members/{user_id}/role",
    response_model=OrganizationResponse,
    summary="Change member role",
)
async def change_member_role(
    organization_id: UUID,
    user_id: UUID,
    request: ChangeMemberRoleRequest,
    _: Annotated[User, Depends(require_role(Role.ADMIN))],
    handler: Annotated[OrganizationHandler, Depends(get_organization_handler)],
) -> OrganizationResponse:
    """Change a member's role. Requires Admin role."""
    command = ChangeMemberRoleCommand(
        organization_id=organization_id,
        user_id=user_id,
        new_role=request.role,
    )
    return await handler.change_member_role(command)

