"""Version 1 endpoints for local repository ingestion."""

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

router = APIRouter(prefix="/repositories", tags=["repositories"])


class RepositoryInventoryRequest(BaseModel):
    """Request payload for scanning a local repository directory."""

    path: str = Field(min_length=1, max_length=1024)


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

    limits = IngestionLimits(
        max_files=settings.ingestion_max_files,
        max_file_size_bytes=settings.ingestion_max_file_size_bytes,
        max_depth=settings.ingestion_max_depth,
        max_entries_scanned=settings.ingestion_max_entries_scanned,
    )

    try:
        return scan_repository_inventory(
            payload.path,
            limits=limits,
            allowed_roots=[settings.codescope_workspace_root],
        )
    except WorkspaceNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except RepositoryBoundaryError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except RepositoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidRepositoryRootError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except IngestionLimitExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc
