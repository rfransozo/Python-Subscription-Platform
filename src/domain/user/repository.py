from abc import ABC, abstractmethod

from src.domain.user.entities import User, UserId


class UserRepository(ABC):
    """Abstract repository for User aggregate."""

    @abstractmethod
    async def get_by_id(self, user_id: UserId) -> User | None:
        """Get user by ID."""
        pass

    @abstractmethod
    async def get_by_email(self, email: str) -> User | None:
        """Get user by email address."""
        pass

    @abstractmethod
    async def save(self, user: User) -> User:
        """Save user (create or update)."""
        pass

    @abstractmethod
    async def delete(self, user_id: UserId) -> None:
        """Delete user by ID."""
        pass

    @abstractmethod
    async def exists_by_email(self, email: str) -> bool:
        """Check if user with email exists."""
        pass

