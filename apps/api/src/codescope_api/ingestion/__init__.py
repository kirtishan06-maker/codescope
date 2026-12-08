"""Secure repository ingestion and inventory scanning."""

from codescope_api.ingestion.exceptions import (
    IngestionError,
    IngestionLimitExceededError,
    InvalidRepositoryRootError,
    RepositoryBoundaryError,
    RepositoryNotFoundError,
    WorkspaceNotConfiguredError,
)
from codescope_api.ingestion.languages import EXCLUDED_DIRS, EXTENSION_TO_LANGUAGE, detect_language
from codescope_api.ingestion.models import (
    DiscoveredFile,
    IngestionLimits,
    InventorySkipStats,
    RepositoryInventory,
)
from codescope_api.ingestion.scanner import scan_repository_inventory

__all__ = [
    "EXCLUDED_DIRS",
    "EXTENSION_TO_LANGUAGE",
    "DiscoveredFile",
    "IngestionError",
    "IngestionLimitExceededError",
    "IngestionLimits",
    "InvalidRepositoryRootError",
    "InventorySkipStats",
    "RepositoryBoundaryError",
    "RepositoryInventory",
    "RepositoryNotFoundError",
    "WorkspaceNotConfiguredError",
    "detect_language",
    "scan_repository_inventory",
]
