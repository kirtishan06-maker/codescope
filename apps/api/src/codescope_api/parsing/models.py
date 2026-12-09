"""Typed models for Tree-sitter parsing, symbols, imports, and analysis results."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class SymbolKind(StrEnum):
    """Supported symbol kinds extracted from source files."""

    MODULE = "module"
    CLASS = "class"
    FUNCTION = "function"
    METHOD = "method"
    INTERFACE = "interface"
    TYPE_ALIAS = "type_alias"
    VARIABLE = "variable"
    ENUM = "enum"
    NAMESPACE = "namespace"


class ImportKind(StrEnum):
    """Classification of import statements across supported languages."""

    DEFAULT = "default"
    NAMED = "named"
    NAMESPACE = "namespace"
    SIDE_EFFECT = "side_effect"
    RELATIVE = "relative"
    FROM = "from"
    ALIAS = "alias"
    STAR = "star"
    DYNAMIC = "dynamic"


class ParseSeverity(StrEnum):
    """Severity of a parse diagnostic."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class Symbol(BaseModel):
    """A structured symbol extracted from a source file."""

    name: str
    qualified_name: str
    kind: SymbolKind
    language: str
    relative_path: str
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    parent_qualified_name: str | None = None
    is_exported: bool = False
    is_async: bool = False
    parameters: list[str] = Field(default_factory=list)
    docstring: str | None = None


class ImportStatement(BaseModel):
    """A structured import extracted from a source file."""

    module: str
    names: list[str] = Field(default_factory=list)
    alias: str | None = None
    kind: ImportKind
    language: str
    relative_path: str
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    is_relative: bool = False
    is_type_only: bool = False


class ParseDiagnostic(BaseModel):
    """A recoverable or non-recoverable parse issue for a single file."""

    relative_path: str
    language: str | None = None
    severity: ParseSeverity = ParseSeverity.ERROR
    message: str
    start_line: int | None = None
    end_line: int | None = None
    code: str | None = None


class FileAnalysis(BaseModel):
    """Parse result for a single source file."""

    relative_path: str
    language: str
    size_bytes: int = Field(ge=0)
    symbols: list[Symbol] = Field(default_factory=list)
    imports: list[ImportStatement] = Field(default_factory=list)
    diagnostics: list[ParseDiagnostic] = Field(default_factory=list)
    parse_ok: bool = True
    has_syntax_errors: bool = False


class AnalysisSummary(BaseModel):
    """Aggregate statistics for a repository analysis run."""

    total_files: int = Field(ge=0)
    analyzed_files: int = Field(ge=0)
    skipped_files: int = Field(ge=0)
    total_symbols: int = Field(ge=0)
    total_imports: int = Field(ge=0)
    total_diagnostics: int = Field(ge=0)
    files_with_syntax_errors: int = Field(ge=0)
    languages: dict[str, int] = Field(default_factory=dict)
    symbol_kinds: dict[str, int] = Field(default_factory=dict)


class RepositoryAnalysis(BaseModel):
    """Full structured analysis of a repository produced by the parsing service."""

    root_name: str
    files: list[FileAnalysis]
    summary: AnalysisSummary
    diagnostics: list[ParseDiagnostic] = Field(default_factory=list)


class AnalyzeRepositoryRequest(BaseModel):
    """Request payload for repository analysis."""

    path: str = Field(min_length=1, max_length=1024)
    languages: list[str] | None = Field(
        default=None,
        description="Optional allowlist of languages to parse. Defaults to all supported.",
    )
