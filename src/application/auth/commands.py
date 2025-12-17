from pydantic import BaseModel, EmailStr, Field


class RegisterCommand(BaseModel):
    """Command to register a new user."""

    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str = Field(..., min_length=2, max_length=255)


class LoginCommand(BaseModel):
    """Command to login a user."""

    email: EmailStr
    password: str


class RefreshTokenCommand(BaseModel):
    """Command to refresh an access token."""

    refresh_token: str

