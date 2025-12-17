from pydantic import BaseModel

from src.application.auth.commands import LoginCommand, RefreshTokenCommand, RegisterCommand
from src.application.shared.exceptions import AuthenticationError, ConflictError
from src.domain.user.entities import User, UserId
from src.infrastructure.auth.jwt import create_access_token, create_refresh_token, decode_token
from src.infrastructure.auth.password import hash_password, verify_password
from src.infrastructure.persistence.unit_of_work import SQLAlchemyUnitOfWork


class TokenResponse(BaseModel):
    """Response containing access and refresh tokens."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    """Response containing user information."""

    id: str
    email: str
    full_name: str
    is_active: bool
    is_verified: bool


class AuthHandler:
    """Handler for authentication use cases."""

    def __init__(self, uow: SQLAlchemyUnitOfWork) -> None:
        self._uow = uow

    async def register(self, command: RegisterCommand) -> tuple[UserResponse, TokenResponse]:
        """Register a new user."""
        # Check if email already exists
        if await self._uow.users.exists_by_email(command.email):
            raise ConflictError(f"User with email {command.email} already exists")

        # Create user
        user = User(
            id=UserId.generate(),
            email=command.email,
            hashed_password=hash_password(command.password),
            full_name=command.full_name,
        )

        await self._uow.users.save(user)
        await self._uow.commit()

        # Generate tokens
        tokens = TokenResponse(
            access_token=create_access_token(user.id.value),
            refresh_token=create_refresh_token(user.id.value),
        )

        user_response = UserResponse(
            id=str(user.id.value),
            email=user.email,
            full_name=user.full_name,
            is_active=user.is_active,
            is_verified=user.is_verified,
        )

        return user_response, tokens

    async def login(self, command: LoginCommand) -> TokenResponse:
        """Login a user and return tokens."""
        user = await self._uow.users.get_by_email(command.email)

        if user is None:
            raise AuthenticationError("Invalid email or password")

        if not verify_password(command.password, user.hashed_password):
            raise AuthenticationError("Invalid email or password")

        if not user.is_active:
            raise AuthenticationError("User account is inactive")

        return TokenResponse(
            access_token=create_access_token(user.id.value),
            refresh_token=create_refresh_token(user.id.value),
        )

    async def refresh_token(self, command: RefreshTokenCommand) -> TokenResponse:
        """Refresh access token using refresh token."""
        token_data = decode_token(command.refresh_token)

        if token_data is None:
            raise AuthenticationError("Invalid refresh token")

        if token_data.token_type != "refresh":
            raise AuthenticationError("Invalid token type")

        user = await self._uow.users.get_by_id(UserId(value=token_data.user_id))

        if user is None:
            raise AuthenticationError("User not found")

        if not user.is_active:
            raise AuthenticationError("User account is inactive")

        return TokenResponse(
            access_token=create_access_token(user.id.value),
            refresh_token=create_refresh_token(user.id.value),
        )

