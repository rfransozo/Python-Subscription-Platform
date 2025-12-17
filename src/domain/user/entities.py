from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from src.domain.shared.entity import Entity
from src.domain.shared.value_objects import EntityId


@dataclass(frozen=True)
class UserId(EntityId):
    """User identifier."""

    @classmethod
    def generate(cls) -> "UserId":
        return cls(value=uuid4())

    @classmethod
    def from_string(cls, value: str) -> "UserId":
        return cls(value=UUID(value))


class User(Entity[UserId]):
    """User entity representing an authenticated user in the system."""

    def __init__(
        self,
        id: UserId,
        email: str,
        hashed_password: str,
        full_name: str,
        is_active: bool = True,
        is_verified: bool = False,
        created_at: datetime | None = None,
        updated_at: datetime | None = None,
    ) -> None:
        super().__init__(id, created_at, updated_at)
        self._email = email
        self._hashed_password = hashed_password
        self._full_name = full_name
        self._is_active = is_active
        self._is_verified = is_verified

    @property
    def email(self) -> str:
        return self._email

    @property
    def hashed_password(self) -> str:
        return self._hashed_password

    @property
    def full_name(self) -> str:
        return self._full_name

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def is_verified(self) -> bool:
        return self._is_verified

    def verify(self) -> None:
        """Mark user as verified."""
        self._is_verified = True
        self._touch()

    def deactivate(self) -> None:
        """Deactivate user account."""
        self._is_active = False
        self._touch()

    def activate(self) -> None:
        """Activate user account."""
        self._is_active = True
        self._touch()

    def update_password(self, hashed_password: str) -> None:
        """Update user's password."""
        self._hashed_password = hashed_password
        self._touch()

    def update_profile(self, full_name: str | None = None, email: str | None = None) -> None:
        """Update user profile information."""
        if full_name is not None:
            self._full_name = full_name
        if email is not None:
            self._email = email
        self._touch()

