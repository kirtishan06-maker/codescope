"""Base protocol and helpers for language-specific symbol/import extractors."""

from __future__ import annotations

from typing import Protocol

from tree_sitter import Node, Tree

from codescope_api.parsing.models import ImportStatement, ParseDiagnostic, Symbol
from codescope_api.parsing.parser import find_error_nodes, node_line_range, node_text


class SymbolExtractor(Protocol):
    """Protocol implemented by each language extractor."""

    language: str

    def extract_symbols(
        self,
        tree: Tree,
        source: bytes,
        relative_path: str,
    ) -> list[Symbol]: ...

    def extract_imports(
        self,
        tree: Tree,
        source: bytes,
        relative_path: str,
    ) -> list[ImportStatement]: ...


def diagnostics_from_errors(
    tree: Tree,
    source: bytes,
    relative_path: str,
    language: str,
) -> list[ParseDiagnostic]:
    """Convert Tree-sitter ERROR / MISSING nodes into diagnostics."""
    diagnostics: list[ParseDiagnostic] = []
    for err in find_error_nodes(tree.root_node):
        start, end = node_line_range(err)
        snippet = node_text(err, source).strip()
        if len(snippet) > 80:
            snippet = snippet[:77] + "..."
        message = "Syntax error"
        if snippet:
            message = f"Syntax error near: {snippet!r}"
        if err.is_missing:
            message = f"Missing node: {err.type}"
        diagnostics.append(
            ParseDiagnostic(
                relative_path=relative_path,
                language=language,
                message=message,
                start_line=start,
                end_line=end,
                code="syntax_error",
            )
        )
    return diagnostics


def child_by_field(node: Node, field: str) -> Node | None:
    """Return the named child for a field, or None."""
    return node.child_by_field_name(field)


def qualified_name(parts: list[str]) -> str:
    """Join non-empty name parts with '.'."""
    return ".".join(p for p in parts if p)
