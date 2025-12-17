class ApplicationException(Exception):
    """Base exception for application layer errors."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class NotFoundError(ApplicationException):
    """Raised when a requested resource is not found."""

    pass


class ValidationError(ApplicationException):
    """Raised when validation fails."""

    pass


class AuthenticationError(ApplicationException):
    """Raised when authentication fails."""

    pass


class AuthorizationError(ApplicationException):
    """Raised when authorization fails."""

    pass


class ConflictError(ApplicationException):
    """Raised when there's a conflict with existing data."""

    pass

