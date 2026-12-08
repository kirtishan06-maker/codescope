"""Typed models for repository inventory configuration and results."""

from pydantic import BaseModel, Field


class IngestionLimits(BaseModel):
    """Resource and traversal limits for repository inventory scanning."""

    max_files: int = Field(default=5000, ge=1, le=100_000)
    max_file_size_bytes: int = Field(default=1_048_576, ge=1, le=104_857_600)
    max_depth: int = Field(default=25, ge=0, le=200)
    max_entries_scanned: int = Field(default=25_000, ge=1, le=500_000)


class DiscoveredFile(BaseModel):
    """Metadata for a single supported source file discovered in a repository."""

    relative_path: str
    language: str
    size_bytes: int = Field(ge=0)


class InventorySkipStats(BaseModel):
    """Counts of filesystem entries excluded or skipped during inventory scanning."""

    excluded_dirs: int = Field(default=0, ge=0)
    symlinks: int = Field(default=0, ge=0)
    unsupported_extensions: int = Field(default=0, ge=0)
    oversized_files: int = Field(default=0, ge=0)
    depth_exceeded: int = Field(default=0, ge=0)
    permission_errors: int = Field(default=0, ge=0)
    vanished_entries: int = Field(default=0, ge=0)


class RepositoryInventory(BaseModel):
    """Deterministic source-file inventory for a validated repository directory."""

    root_name: str
    total_files: int = Field(ge=0)
    total_size_bytes: int = Field(ge=0)
    languages: dict[str, int]
    files: list[DiscoveredFile]
    skipped: InventorySkipStats
