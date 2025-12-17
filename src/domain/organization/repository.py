from abc import ABC, abstractmethod

from src.domain.organization.entities import Organization, OrganizationId
from src.domain.user.entities import UserId


class OrganizationRepository(ABC):
    """Abstract repository for Organization aggregate."""

    @abstractmethod
    async def get_by_id(self, org_id: OrganizationId) -> Organization | None:
        """Get organization by ID."""
        pass

    @abstractmethod
    async def save(self, organization: Organization) -> Organization:
        """Save organization (create or update)."""
        pass

    @abstractmethod
    async def delete(self, org_id: OrganizationId) -> None:
        """Delete organization by ID."""
        pass

    @abstractmethod
    async def list_by_user(self, user_id: UserId) -> list[Organization]:
        """List all organizations where user is a member."""
        pass

    @abstractmethod
    async def exists_by_name(self, name: str) -> bool:
        """Check if organization with name exists."""
        pass

