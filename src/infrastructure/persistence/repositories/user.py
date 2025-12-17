from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.user.entities import User, UserId
from src.domain.user.repository import UserRepository
from src.infrastructure.persistence.models import UserModel


class SQLAlchemyUserRepository(UserRepository):
    """SQLAlchemy implementation of UserRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_entity(self, model: UserModel) -> User:
        """Convert SQLAlchemy model to domain entity."""
        return User(
            id=UserId(value=model.id),
            email=model.email,
            hashed_password=model.hashed_password,
            full_name=model.full_name,
            is_active=model.is_active,
            is_verified=model.is_verified,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    def _to_model(self, entity: User) -> UserModel:
        """Convert domain entity to SQLAlchemy model."""
        return UserModel(
            id=entity.id.value,
            email=entity.email,
            hashed_password=entity.hashed_password,
            full_name=entity.full_name,
            is_active=entity.is_active,
            is_verified=entity.is_verified,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )

    async def get_by_id(self, user_id: UserId) -> User | None:
        """Get user by ID."""
        result = await self._session.execute(
            select(UserModel).where(UserModel.id == user_id.value)
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_email(self, email: str) -> User | None:
        """Get user by email address."""
        result = await self._session.execute(
            select(UserModel).where(UserModel.email == email)
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def save(self, user: User) -> User:
        """Save user (create or update)."""
        existing = await self._session.get(UserModel, user.id.value)
        
        if existing:
            # Update existing
            existing.email = user.email
            existing.hashed_password = user.hashed_password
            existing.full_name = user.full_name
            existing.is_active = user.is_active
            existing.is_verified = user.is_verified
            existing.updated_at = user.updated_at
            await self._session.flush()
            return self._to_entity(existing)
        else:
            # Create new
            model = self._to_model(user)
            self._session.add(model)
            await self._session.flush()
            return self._to_entity(model)

    async def delete(self, user_id: UserId) -> None:
        """Delete user by ID."""
        result = await self._session.execute(
            select(UserModel).where(UserModel.id == user_id.value)
        )
        model = result.scalar_one_or_none()
        if model:
            await self._session.delete(model)
            await self._session.flush()

    async def exists_by_email(self, email: str) -> bool:
        """Check if user with email exists."""
        result = await self._session.execute(
            select(UserModel.id).where(UserModel.email == email)
        )
        return result.scalar_one_or_none() is not None

