from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field

from src.application.auth.commands import LoginCommand, RefreshTokenCommand, RegisterCommand
from src.application.auth.handlers import AuthHandler, TokenResponse, UserResponse
from src.domain.user.entities import User
from src.infrastructure.api.dependencies import get_auth_handler
from src.infrastructure.auth.permissions import get_current_active_user

router = APIRouter()


class RegisterRequest(BaseModel):
    """Request body for user registration."""

    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str = Field(..., min_length=2, max_length=255)


class RegisterResponse(BaseModel):
    """Response for user registration."""

    user: UserResponse
    tokens: TokenResponse


class RefreshRequest(BaseModel):
    """Request body for token refresh."""

    refresh_token: str


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def register(
    request: RegisterRequest,
    handler: Annotated[AuthHandler, Depends(get_auth_handler)],
) -> RegisterResponse:
    """Register a new user account."""
    command = RegisterCommand(
        email=request.email,
        password=request.password,
        full_name=request.full_name,
    )
    user, tokens = await handler.register(command)
    return RegisterResponse(user=user, tokens=tokens)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login user",
)
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    handler: Annotated[AuthHandler, Depends(get_auth_handler)],
) -> TokenResponse:
    """Login and get access tokens."""
    command = LoginCommand(
        email=form_data.username,  # OAuth2 uses "username" field
        password=form_data.password,
    )
    return await handler.login(command)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
)
async def refresh_token(
    request: RefreshRequest,
    handler: Annotated[AuthHandler, Depends(get_auth_handler)],
) -> TokenResponse:
    """Refresh access token using refresh token."""
    command = RefreshTokenCommand(refresh_token=request.refresh_token)
    return await handler.refresh_token(command)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user",
)
async def get_me(
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> UserResponse:
    """Get the current authenticated user."""
    return UserResponse(
        id=str(current_user.id.value),
        email=current_user.email,
        full_name=current_user.full_name,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
    )

