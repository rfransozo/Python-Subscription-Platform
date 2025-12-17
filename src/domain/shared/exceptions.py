class DomainException(Exception):
    """Base exception for domain errors."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class EntityNotFoundError(DomainException):
    """Raised when an entity is not found."""

    pass


class InvalidOperationError(DomainException):
    """Raised when an operation is not valid for the current state."""

    pass


class ValidationError(DomainException):
    """Raised when validation fails."""

    pass

