"""Typed, framework-independent models for repository dependency graphs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

NodeKind = Literal["file", "symbol", "external", "unresolved"]
EdgeKind = Literal["imports", "contains", "references"]
Confidence = Literal["exact", "ambiguous", "external", "unresolved"]


class GraphNode(BaseModel):
    id: str
    kind: NodeKind
    label: str
    path: str | None = None
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    source: str
    target: str
    kind: EdgeKind = "imports"
    confidence: Confidence = "exact"
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class ImportRecord(BaseModel):
    source: str = Field(description="Importer repository-relative path")
    module: str = Field(description="Raw import/module specifier")
    candidates: list[str] = Field(
        default_factory=list, description="Resolved repository-relative candidates"
    )
    external: bool = False


class GraphRequest(BaseModel):
    files: list[str] = Field(default_factory=list)
    imports: list[ImportRecord] = Field(default_factory=list)
    include_external: bool = True


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    strongly_connected_components: list[list[str]]
    cycles: list[list[str]]
    topological_order: list[str]
    cyclic_residual: list[str]
