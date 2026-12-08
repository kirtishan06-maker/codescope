"""Domain exceptions for repository ingestion and validation."""


class IngestionError(Exception):
    """Base exception for repository ingestion failures."""


class WorkspaceNotConfiguredError(IngestionError):
    """Raised when a required workspace root is unset or unavailable."""


class RepositoryNotFoundError(IngestionError):
    """Raised when the requested repository root does not exist."""


class InvalidRepositoryRootError(IngestionError):
    """Raised when the requested repository path is invalid or not a directory."""


class RepositoryBoundaryError(IngestionError):
    """Raised when a path escapes the allowed workspace or repository boundary."""


class IngestionLimitExceededError(IngestionError):
    """Raised when repository scanning exceeds configured resource limits."""
