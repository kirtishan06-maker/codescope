"""Typed request and response models for change-impact analysis."""

from __future__ import annotations

from pydantic import BaseModel, Field

from codescope_api.graph.models import ImportRecord


class ImpactRequest(BaseModel):
    """Repository inventory and changed paths used to calculate impact."""

    files: list[str] = Field(default_factory=list)
    imports: list[ImportRecord] = Field(default_factory=list)
    changed_files: list[str] = Field(min_length=1)
    max_depth: int = Field(default=10, ge=1, le=100)
    include_external: bool = False


class ImpactedFile(BaseModel):
    path: str
    distance: int = Field(ge=1)
    direct: bool


class ImpactResponse(BaseModel):
    changed_files: list[str]
    impacted_files: list[ImpactedFile]
    direct_count: int
    transitive_count: int
    total_impacted: int
    max_depth_reached: int
    risk_score: int = Field(ge=0, le=100)
    risk_level: str
    risk_factors: list[str]
    truncated: bool
