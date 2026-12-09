"""TypeScript / TSX symbol and import extraction (extends JavaScript extractor)."""

from __future__ import annotations

from tree_sitter import Node, Tree

from codescope_api.parsing.extractors.base import child_by_field, qualified_name
from codescope_api.parsing.extractors.javascript import (
    JavaScriptExtractor,
    _collect_exported_names,
    _module_name_from_path,
)
from codescope_api.parsing.models import Symbol, SymbolKind
from codescope_api.parsing.parser import node_line_range, node_text


class TypeScriptExtractor(JavaScriptExtractor):
    """
    TypeScript / TSX extractor.

    Reuses JavaScript class/function/import extraction and adds
    interface and type-alias symbols.
    """

    def __init__(self, language: str = "typescript") -> None:
        super().__init__(language=language)

    def extract_symbols(
        self,
        tree: Tree,
        source: bytes,
        relative_path: str,
    ) -> list[Symbol]:
        symbols: list[Symbol] = []
        module_name = _module_name_from_path(relative_path)

        symbols.append(
            Symbol(
                name=module_name,
                qualified_name=module_name,
                kind=SymbolKind.MODULE,
                language=self.language,
                relative_path=relative_path,
                start_line=1,
                end_line=max(1, tree.root_node.end_point[0] + 1),
                is_exported=True,
            )
        )

        exported = _collect_exported_names(tree.root_node, source)
        self._collect_ts_symbols(
            tree.root_node,
            source,
            relative_path,
            parent_parts=[module_name],
            symbols=symbols,
            exported_names=exported,
        )
        return symbols

    def _collect_ts_symbols(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
        parent_parts: list[str],
        symbols: list[Symbol],
        exported_names: set[str],
        inside_class: str | None = None,
    ) -> None:
        for child in node.children:
            if child.type == "interface_declaration":
                self._handle_interface(
                    child, source, relative_path, parent_parts, symbols, exported_names
                )
                continue

            if child.type == "type_alias_declaration":
                self._handle_type_alias(
                    child, source, relative_path, parent_parts, symbols, exported_names
                )
                continue

            if child.type == "enum_declaration":
                self._handle_enum(
                    child, source, relative_path, parent_parts, symbols, exported_names
                )
                continue

            if child.type == "class_declaration":
                self._handle_class(
                    child, source, relative_path, parent_parts, symbols, exported_names
                )
                continue

            if child.type == "export_statement":
                for sub in child.children:
                    if sub.type == "interface_declaration":
                        self._handle_interface(
                            sub,
                            source,
                            relative_path,
                            parent_parts,
                            symbols,
                            exported_names,
                            force_exported=True,
                        )
                    elif sub.type == "type_alias_declaration":
                        self._handle_type_alias(
                            sub,
                            source,
                            relative_path,
                            parent_parts,
                            symbols,
                            exported_names,
                            force_exported=True,
                        )
                    elif sub.type == "enum_declaration":
                        self._handle_enum(
                            sub,
                            source,
                            relative_path,
                            parent_parts,
                            symbols,
                            exported_names,
                            force_exported=True,
                        )
                    elif sub.type == "class_declaration":
                        self._handle_class(
                            sub,
                            source,
                            relative_path,
                            parent_parts,
                            symbols,
                            exported_names,
                            force_exported=True,
                        )
                    elif sub.type in (
                        "function_declaration",
                        "generator_function_declaration",
                    ):
                        self._handle_function(
                            sub,
                            source,
                            relative_path,
                            parent_parts,
                            symbols,
                            force_exported=True,
                        )
                    elif sub.type == "lexical_declaration":
                        self._handle_lexical(
                            sub,
                            source,
                            relative_path,
                            parent_parts,
                            symbols,
                            force_exported=True,
                        )
                continue

            if child.type in ("function_declaration", "generator_function_declaration"):
                self._handle_function(
                    child, source, relative_path, parent_parts, symbols, exported_names
                )
                continue

            if child.type == "lexical_declaration":
                self._handle_lexical(
                    child, source, relative_path, parent_parts, symbols, exported_names
                )
                continue

            if child.type == "method_definition" and inside_class:
                name_node = child_by_field(child, "name")
                if name_node is None:
                    continue
                name = node_text(name_node, source)
                qname = qualified_name([*parent_parts, name])
                start, end = node_line_range(child)
                is_async = any(c.type == "async" for c in child.children)
                symbols.append(
                    Symbol(
                        name=name,
                        qualified_name=qname,
                        kind=SymbolKind.METHOD,
                        language=self.language,
                        relative_path=relative_path,
                        start_line=start,
                        end_line=end,
                        parent_qualified_name=qualified_name(parent_parts) or None,
                        is_exported=False,
                        is_async=is_async,
                    )
                )
                continue

            if child.type in (
                "statement_block",
                "program",
                "class_body",
                "if_statement",
                "else_clause",
                "for_statement",
                "while_statement",
                "try_statement",
                "catch_clause",
                "finally_clause",
                "internal_module",
                "module",
            ):
                self._collect_ts_symbols(
                    child,
                    source,
                    relative_path,
                    parent_parts,
                    symbols,
                    exported_names,
                    inside_class=inside_class,
                )

    def _handle_interface(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
        parent_parts: list[str],
        symbols: list[Symbol],
        exported_names: set[str],
        force_exported: bool = False,
    ) -> None:
        name_node = child_by_field(node, "name")
        if name_node is None:
            return
        name = node_text(name_node, source)
        qname = qualified_name([*parent_parts, name])
        start, end = node_line_range(node)
        symbols.append(
            Symbol(
                name=name,
                qualified_name=qname,
                kind=SymbolKind.INTERFACE,
                language=self.language,
                relative_path=relative_path,
                start_line=start,
                end_line=end,
                parent_qualified_name=qualified_name(parent_parts) or None,
                is_exported=force_exported or name in exported_names,
            )
        )

    def _handle_type_alias(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
        parent_parts: list[str],
        symbols: list[Symbol],
        exported_names: set[str],
        force_exported: bool = False,
    ) -> None:
        name_node = child_by_field(node, "name")
        if name_node is None:
            return
        name = node_text(name_node, source)
        qname = qualified_name([*parent_parts, name])
        start, end = node_line_range(node)
        symbols.append(
            Symbol(
                name=name,
                qualified_name=qname,
                kind=SymbolKind.TYPE_ALIAS,
                language=self.language,
                relative_path=relative_path,
                start_line=start,
                end_line=end,
                parent_qualified_name=qualified_name(parent_parts) or None,
                is_exported=force_exported or name in exported_names,
            )
        )

    def _handle_enum(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
        parent_parts: list[str],
        symbols: list[Symbol],
        exported_names: set[str],
        force_exported: bool = False,
    ) -> None:
        name_node = child_by_field(node, "name")
        if name_node is None:
            return
        name = node_text(name_node, source)
        qname = qualified_name([*parent_parts, name])
        start, end = node_line_range(node)
        symbols.append(
            Symbol(
                name=name,
                qualified_name=qname,
                kind=SymbolKind.ENUM,
                language=self.language,
                relative_path=relative_path,
                start_line=start,
                end_line=end,
                parent_qualified_name=qualified_name(parent_parts) or None,
                is_exported=force_exported or name in exported_names,
            )
        )
