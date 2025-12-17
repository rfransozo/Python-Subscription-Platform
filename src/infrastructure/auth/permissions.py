from collections.abc import Callable
from functools import wraps
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.organization.entities import OrganizationId
from src.domain.organization.value_objects import Role
from src.domain.user.entities import User, UserId
from src.infrastructure.auth.jwt import decode_token
from src.infrastructure.persistence.database import get_async_session
from src.infrastructure.persistence.repositories import (
    SQLAlchemyOrganizationRepository,
    SQLAlchemyUserRepository,
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    session: Annotated[AsyncSession, Depends(get_async_session)],
) -> User:
    """Get the current authenticated user from JWT token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    token_data = decode_token(token)
    if token_data is None:
        raise credentials_exception

    if token_data.token_type != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_repo = SQLAlchemyUserRepository(session)
    user = await user_repo.get_by_id(UserId(value=token_data.user_id))

    if user is None:
        raise credentials_exception

    return user


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Get the current active user."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )
    return current_user


class RequireRole:
    """Dependency for requiring a specific role in an organization."""

    def __init__(self, min_role: Role) -> None:
        self.min_role = min_role

    async def __call__(
        self,
        organization_id: UUID,
        current_user: Annotated[User, Depends(get_current_active_user)],
        session: Annotated[AsyncSession, Depends(get_async_session)],
    ) -> User:
        """Check if user has required role in organization."""
        org_repo = SQLAlchemyOrganizationRepository(session)
        organization = await org_repo.get_by_id(OrganizationId(value=organization_id))

        if organization is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found",
            )

        user_role = organization.get_member_role(current_user.id)
        if user_role is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this organization",
            )

        if not user_role.has_permission(self.min_role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires {self.min_role.value} role or higher",
            )

        return current_user


def require_role(min_role: Role) -> RequireRole:
    """Factory for role requirement dependency."""
    return RequireRole(min_role)


class RequireOrgMembership:
    """Dependency for requiring membership in an organization."""

    async def __call__(
        self,
        organization_id: UUID,
        current_user: Annotated[User, Depends(get_current_active_user)],
        session: Annotated[AsyncSession, Depends(get_async_session)],
    ) -> User:
        """Check if user is a member of the organization."""
        org_repo = SQLAlchemyOrganizationRepository(session)
        organization = await org_repo.get_by_id(OrganizationId(value=organization_id))

        if organization is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found",
            )

        if not organization.is_member(current_user.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this organization",
            )

        return current_user


require_org_membership = RequireOrgMembership()

