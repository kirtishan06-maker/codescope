"""Version 1 endpoints for local repository ingestion and analysis."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from codescope_api.core.config import Settings, get_settings
from codescope_api.ingestion import (
    IngestionLimitExceededError,
    IngestionLimits,
    InvalidRepositoryRootError,
    RepositoryBoundaryError,
    RepositoryInventory,
    RepositoryNotFoundError,
    WorkspaceNotConfiguredError,
    scan_repository_inventory,
)
from codescope_api.parsing import AnalyzeRepositoryRequest, ParsingService, RepositoryAnalysis

router = APIRouter(prefix="/repositories", tags=["repositories"])


class RepositoryInventoryRequest(BaseModel):
    """Request payload for scanning a local repository directory."""

    path: str = Field(min_length=1, max_length=1024)


def _inventory_limits(settings: Settings) -> IngestionLimits:
    return IngestionLimits(
        max_files=settings.ingestion_max_files,
        max_file_size_bytes=settings.ingestion_max_file_size_bytes,
        max_depth=settings.ingestion_max_depth,
        max_entries_scanned=settings.ingestion_max_entries_scanned,
    )


def _map_ingestion_errors(exc: Exception) -> HTTPException:
    if isinstance(exc, WorkspaceNotConfiguredError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    if isinstance(exc, RepositoryBoundaryError):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    if isinstance(exc, RepositoryNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    if isinstance(exc, InvalidRepositoryRootError):
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    if isinstance(exc, IngestionLimitExceededError):
        return HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        )
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Unexpected ingestion error.",
    )


@router.post(
    "/inventory",
    response_model=RepositoryInventory,
    summary="Inventory source files in a local repository directory",
)
def create_repository_inventory(
    payload: RepositoryInventoryRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> RepositoryInventory:
    """Validate repository boundaries and return a deterministic file inventory."""
    if settings.codescope_workspace_root is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Repository workspace root is not configured.",
        )

    try:
        return scan_repository_inventory(
            payload.path,
            limits=_inventory_limits(settings),
            allowed_roots=[settings.codescope_workspace_root],
        )
    except (
        WorkspaceNotConfiguredError,
        RepositoryBoundaryError,
        RepositoryNotFoundError,
        InvalidRepositoryRootError,
        IngestionLimitExceededError,
    ) as exc:
        raise _map_ingestion_errors(exc) from exc


@router.post(
    "/analyze",
    response_model=RepositoryAnalysis,
    summary="Parse a local repository and extract symbols and imports",
)
def analyze_repository(
    payload: AnalyzeRepositoryRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> RepositoryAnalysis:
    """
    Inventory then parse source files with Tree-sitter.

    Returns structured symbols, imports, diagnostics, and summary statistics.
    Malformed files produce diagnostics without aborting the whole analysis.
    """
    if settings.codescope_workspace_root is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Repository workspace root is not configured.",
        )

    service = ParsingService()
    try:
        return service.analyze_repository(
            payload.path,
            limits=_inventory_limits(settings),
            allowed_roots=[settings.codescope_workspace_root],
            languages=payload.languages,
        )
    except (
        WorkspaceNotConfiguredError,
        RepositoryBoundaryError,
        RepositoryNotFoundError,
        InvalidRepositoryRootError,
        IngestionLimitExceededError,
    ) as exc:
        raise _map_ingestion_errors(exc) from exc
