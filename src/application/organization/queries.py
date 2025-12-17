from uuid import UUID

from pydantic import BaseModel


class GetOrganizationQuery(BaseModel):
    """Query to get an organization by ID."""

    organization_id: UUID


class ListUserOrganizationsQuery(BaseModel):
    """Query to list organizations for a user."""

    user_id: UUID

