

"
"""Version 1 endpoints for local repository ingestion and analysis."""

import re
from pathlib import Path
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
from codescope_api.parsing import (
    AnalyzeRepositoryRequest,
    ParsingService,
    RepositoryAnalysis,
)
from codescope_api.parsing.languages import is_parseable
from codescope_api.parsing.models import Symbol, SymbolKind

router = APIRouter(prefix="/repositories", tags=["repositories"])


class RepositoryInventoryRequest(BaseModel):
    """Request payload for scanning a local repository directory."""

    path: str = Field(min_length=1, max_length=1024)


class SymbolSearchRequest(BaseModel):
    """Request payload for searching extracted repository symbols."""

    path: str = Field(min_length=1, max_length=1024)
    query: str = Field(min_length=1, max_length=128)
    exact: bool = False
    kind: SymbolKind | None = None
    language: str | None = Field(default=None, max_length=32)
    file_path: str | None = Field(default=None, max_length=256)
    limit: int = Field(default=100, ge=1, le=500)


class SymbolSearchResponse(BaseModel):
    """Response containing matching repository symbols."""

    repository: str
    query: str
    total_matches: int
    results: list[Symbol]


class SymbolBrowseRequest(BaseModel):
    """Request payload for browsing extracted repository symbols."""

    path: str = Field(min_length=1, max_length=1024)
    query: str | None = Field(default=None, max_length=128)
    kind: SymbolKind | None = None
    language: str | None = Field(default=None, max_length=32)
    file_path: str | None = Field(default=None, max_length=256)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)


class SymbolBrowseResponse(BaseModel):
    """Paginated response containing repository symbol definitions."""

    repository: str
    total: int
    page: int
    page_size: int
    total_pages: int
    results: list[Symbol]


class SymbolReferenceRequest(BaseModel):
    """Request payload for lexical symbol-reference search."""

    path: str = Field(min_length=1, max_length=1024)
    query: str = Field(min_length=1, max_length=128)
    limit: int = Field(default=100, ge=1, le=500)


class SymbolReference(BaseModel):
    """One lexical occurrence of a symbol identifier."""

    relative_path: str
    line: int
    column: int
    context: str


class SymbolReferenceResponse(BaseModel):
    """Response containing lexical symbol-reference matches."""

    query: str
    total_matches: int
    truncated: bool
    references: list[SymbolReference]


def _inventory_limits(settings: Settings) -> IngestionLimits:
    """Build repository ingestion limits from application settings."""

    return IngestionLimits(
        max_files=settings.ingestion_max_files,
        max_file_size_bytes=settings.ingestion_max_file_size_bytes,
        max_depth=settings.ingestion_max_depth,
        max_entries_scanned=settings.ingestion_max_entries_scanned,
    )


def _map_ingestion_errors(exc: Exception) -> HTTPException:
    """Translate repository ingestion errors into HTTP responses."""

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
    "/symbols",
    response_model=SymbolBrowseResponse,
    summary="Browse extracted repository symbol definitions",
)
def browse_repository_symbols(
    payload: SymbolBrowseRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> SymbolBrowseResponse:
    """Return a filtered, deterministically ordered, paginated symbol inventory."""

    if settings.codescope_workspace_root is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Repository workspace root is not configured.",
        )

    try:
        analysis = ParsingService().analyze_repository(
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

    query = (payload.query or "").strip().casefold()

    language_filter = (
        payload.language.strip().casefold()
        if payload.language and payload.language.strip()
        else None
    )

    path_filter = (
        payload.file_path.replace("\\", "/").strip().casefold()
        if payload.file_path and payload.file_path.strip()
        else None
    )

    matches: list[Symbol] = []

    for file in analysis.files:
        normalized_path = file.relative_path.replace("\\", "/").casefold()

        if path_filter and path_filter not in normalized_path:
            continue

        if language_filter and file.language.casefold() != language_filter:
            continue

        for symbol in file.symbols:
            if payload.kind and symbol.kind != payload.kind:
                continue

            if query and not (
                query in symbol.name.casefold()
                or query in symbol.qualified_name.casefold()
            ):
                continue

            matches.append(symbol)

    matches.sort(
        key=lambda symbol: (
            symbol.relative_path.casefold(),
            symbol.start_line,
            symbol.qualified_name.casefold(),
            symbol.kind.value if hasattr(symbol.kind, "value") else str(symbol.kind),
        )
    )

    total = len(matches)
    start = (payload.page - 1) * payload.page_size
    results = matches[start : start + payload.page_size]
    total_pages = (total + payload.page_size - 1) // payload.page_size

    return SymbolBrowseResponse(
        repository=analysis.root_name,
        total=total,
        page=payload.page,
        page_size=payload.page_size,
        total_pages=total_pages,
        results=results,
    )


@router.post(
    "/search-symbols",
    response_model=SymbolSearchResponse,
    summary="Search extracted symbols in a local repository",
)
def search_repository_symbols(
    payload: SymbolSearchRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> SymbolSearchResponse:
    """Search symbols using the existing secure repository analysis pipeline."""

    if settings.codescope_workspace_root is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Repository workspace root is not configured.",
        )

    try:
        analysis = ParsingService().analyze_repository(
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

    query = payload.query.strip().casefold()

    if not query:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Search query cannot contain only whitespace.",
        )

    language_filter = (
        payload.language.casefold() if payload.language else None
    )
    path_filter = (
        payload.file_path.replace("\\", "/").casefold()
        if payload.file_path
        else None
    )

    matches: list[Symbol] = []

    for file in analysis.files:
        normalized_path = file.relative_path.replace("\\", "/").casefold()

        if path_filter and path_filter not in normalized_path:
            continue

        if language_filter and file.language.casefold() != language_filter:
            continue

        for symbol in file.symbols:
            if payload.kind and symbol.kind != payload.kind:
                continue

            searchable = (
                symbol.name.casefold(),
                symbol.qualified_name.casefold(),
            )

            if payload.exact:
                matched = any(value == query for value in searchable)
            else:
                matched = any(query in value for value in searchable)

            if matched:
                matches.append(symbol)

    matches.sort(
        key=lambda symbol: (
            symbol.relative_path.casefold(),
            symbol.start_line,
            symbol.qualified_name.casefold(),
        )
    )

    return SymbolSearchResponse(
        repository=analysis.root_name,
        query=payload.query.strip(),
        total_matches=len(matches),
        results=matches[: payload.limit],
    )


@router.post(
    "/search-references",
    response_model=SymbolReferenceResponse,
    summary="Find lexical references to an identifier in a repository",
)
def search_symbol_references(
    payload: SymbolReferenceRequest,
    settings: Annotated[Settings, Depends(get_settings)],
) -> SymbolReferenceResponse:
    """Find identifier-token occurrences in supported source files.

    This is lexical matching, not semantic reference resolution. It may include
    definitions, comments, and strings, and does not infer symbol bindings.
    """

    if settings.codescope_workspace_root is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Repository workspace root is not configured.",
        )

    query = payload.query.strip()

    if not re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*", query):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Query must be a valid identifier.",
        )

    try:
        inventory = scan_repository_inventory(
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

    # Use the validated inventory root rather than resolving the request path
    # independently. Each discovered file is read only after inventory checks.
    root = Path(payload.path).resolve()
    token_pattern = re.compile(
        rf"(?<![A-Za-z0-9_$]){re.escape(query)}(?![A-Za-z0-9_$])"
    )

    references: list[SymbolReference] = []
    total_matches = 0

    for discovered in inventory.files:
        if not is_parseable(discovered.language):
            continue

        source_path = (root / discovered.relative_path).resolve()

        # Guard against paths escaping the validated repository root.
        try:
            source_path.relative_to(root)
        except ValueError:
            continue

        try:
            source_text = source_path.read_text(
                encoding="utf-8",
                errors="replace",
            )
        except OSError:
            continue

        for line_number, line_text in enumerate(
            source_text.splitlines(),
            start=1,
        ):
            for match in token_pattern.finditer(line_text):
                total_matches += 1

                if len(references) < payload.limit:
                    references.append(
                        SymbolReference(
                            relative_path=discovered.relative_path,
                            line=line_number,
                            column=match.start() + 1,
                            context=line_text.strip()[:300],
                        )
                    )

    return SymbolReferenceResponse(
        query=query,
        total_matches=total_matches,
        truncated=total_matches > payload.limit,
        references=references,
    )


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
