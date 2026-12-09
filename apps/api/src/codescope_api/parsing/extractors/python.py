"""Python symbol and import extraction using Tree-sitter."""

from __future__ import annotations

from tree_sitter import Node, Tree

from codescope_api.parsing.extractors.base import (
    child_by_field,
    qualified_name,
)
from codescope_api.parsing.models import ImportKind, ImportStatement, Symbol, SymbolKind
from codescope_api.parsing.parser import node_line_range, node_text, walk_tree


class PythonExtractor:
    """Extract symbols and imports from Python source."""

    language = "python"

    def extract_symbols(
        self,
        tree: Tree,
        source: bytes,
        relative_path: str,
    ) -> list[Symbol]:
        symbols: list[Symbol] = []
        module_name = _module_name_from_path(relative_path)

        # Module-level symbol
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

        self._walk_scope(
            node=tree.root_node,
            source=source,
            relative_path=relative_path,
            parent_parts=[module_name],
            parent_kind=SymbolKind.MODULE,
            symbols=symbols,
        )
        return symbols

    def _walk_scope(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
        parent_parts: list[str],
        parent_kind: SymbolKind,
        symbols: list[Symbol],
    ) -> None:
        for child in node.children:
            if child.type == "class_definition":
                name_node = child_by_field(child, "name")
                if name_node is None:
                    continue
                name = node_text(name_node, source)
                qname = qualified_name([*parent_parts, name])
                start, end = node_line_range(child)
                symbols.append(
                    Symbol(
                        name=name,
                        qualified_name=qname,
                        kind=SymbolKind.CLASS,
                        language=self.language,
                        relative_path=relative_path,
                        start_line=start,
                        end_line=end,
                        parent_qualified_name=qualified_name(parent_parts) or None,
                        is_exported=not name.startswith("_"),
                    )
                )
                body = child_by_field(child, "body")
                if body is not None:
                    self._walk_scope(
                        body,
                        source,
                        relative_path,
                        [*parent_parts, name],
                        SymbolKind.CLASS,
                        symbols,
                    )
                continue

            if child.type in ("function_definition", "async_function_definition"):
                name_node = child_by_field(child, "name")
                if name_node is None:
                    continue
                name = node_text(name_node, source)
                is_async = child.type == "async_function_definition" or any(
                    c.type == "async" for c in child.children
                )
                kind = (
                    SymbolKind.METHOD
                    if parent_kind in (SymbolKind.CLASS, SymbolKind.INTERFACE)
                    else SymbolKind.FUNCTION
                )
                qname = qualified_name([*parent_parts, name])
                start, end = node_line_range(child)
                params = _extract_parameters(child, source)
                docstring = _extract_docstring(child, source)
                symbols.append(
                    Symbol(
                        name=name,
                        qualified_name=qname,
                        kind=kind,
                        language=self.language,
                        relative_path=relative_path,
                        start_line=start,
                        end_line=end,
                        parent_qualified_name=qualified_name(parent_parts) or None,
                        is_exported=not name.startswith("_"),
                        is_async=is_async,
                        parameters=params,
                        docstring=docstring,
                    )
                )
                # Nested functions
                body = child_by_field(child, "body")
                if body is not None:
                    self._walk_scope(
                        body,
                        source,
                        relative_path,
                        [*parent_parts, name],
                        kind,
                        symbols,
                    )
                continue

            # Recurse into blocks that may contain definitions (if/else, try, etc.)
            if child.type in (
                "block",
                "if_statement",
                "elif_clause",
                "else_clause",
                "for_statement",
                "while_statement",
                "with_statement",
                "try_statement",
                "except_clause",
                "finally_clause",
                "match_statement",
                "case_clause",
            ):
                self._walk_scope(child, source, relative_path, parent_parts, parent_kind, symbols)

    def extract_imports(
        self,
        tree: Tree,
        source: bytes,
        relative_path: str,
    ) -> list[ImportStatement]:
        imports: list[ImportStatement] = []
        for node in walk_tree(tree.root_node):
            if node.type == "import_statement":
                imports.extend(self._parse_import_statement(node, source, relative_path))
            elif node.type == "import_from_statement":
                imports.extend(self._parse_import_from(node, source, relative_path))
        return imports

    def _parse_import_statement(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
    ) -> list[ImportStatement]:
        results: list[ImportStatement] = []
        start, end = node_line_range(node)
        for child in node.children:
            if child.type == "dotted_name":
                module = node_text(child, source)
                results.append(
                    ImportStatement(
                        module=module,
                        names=[],
                        kind=ImportKind.NAMED,
                        language=self.language,
                        relative_path=relative_path,
                        start_line=start,
                        end_line=end,
                        is_relative=False,
                    )
                )
            elif child.type == "aliased_import":
                name_node = child_by_field(child, "name")
                alias_node = child_by_field(child, "alias")
                if name_node is None:
                    continue
                module = node_text(name_node, source)
                alias = node_text(alias_node, source) if alias_node else None
                results.append(
                    ImportStatement(
                        module=module,
                        names=[],
                        alias=alias,
                        kind=ImportKind.ALIAS,
                        language=self.language,
                        relative_path=relative_path,
                        start_line=start,
                        end_line=end,
                        is_relative=False,
                    )
                )
        return results

    def _parse_import_from(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
    ) -> list[ImportStatement]:
        start, end = node_line_range(node)
        module_node = child_by_field(node, "module_name")
        module = node_text(module_node, source) if module_node else ""

        # Relative dots
        is_relative = False
        relative_level = 0
        for child in node.children:
            if child.type == "relative_import":
                is_relative = True
                text = node_text(child, source)
                relative_level = text.count(".")
                # relative_import may contain the module name after dots
                if module_node is None:
                    # Try to get dotted name inside relative_import
                    for sub in child.children:
                        if sub.type == "dotted_name":
                            module = node_text(sub, source)
                            break
                break
            if child.type == "import_prefix":
                is_relative = True
                relative_level = node_text(child, source).count(".")

        if is_relative and relative_level > 0 and not module.startswith("."):
            module = ("." * relative_level) + module

        # Star import
        for child in node.children:
            if child.type == "wildcard_import":
                return [
                    ImportStatement(
                        module=module or ".",
                        names=["*"],
                        kind=ImportKind.STAR,
                        language=self.language,
                        relative_path=relative_path,
                        start_line=start,
                        end_line=end,
                        is_relative=is_relative,
                    )
                ]

        names: list[str] = []
        alias: str | None = None
        for child in node.children:
            if child.type == "dotted_name" and child != module_node:
                names.append(node_text(child, source))
            elif child.type == "aliased_import":
                name_node = child_by_field(child, "name")
                alias_node = child_by_field(child, "alias")
                if name_node is not None:
                    names.append(node_text(name_node, source))
                    if alias_node is not None:
                        alias = node_text(alias_node, source)

        kind = ImportKind.RELATIVE if is_relative else ImportKind.FROM
        if alias:
            kind = ImportKind.ALIAS

        return [
            ImportStatement(
                module=module or ".",
                names=names,
                alias=alias,
                kind=kind,
                language=self.language,
                relative_path=relative_path,
                start_line=start,
                end_line=end,
                is_relative=is_relative,
            )
        ]


def _module_name_from_path(relative_path: str) -> str:
    """Derive a module-style name from a relative file path."""
    path = relative_path.replace("\\", "/")
    if path.endswith(".py"):
        path = path[:-3]
    if path.endswith("/__init__"):
        path = path[: -len("/__init__")]
    return path.replace("/", ".") or "__main__"


def _extract_parameters(func_node: Node, source: bytes) -> list[str]:
    """Extract simple parameter names from a function definition."""
    params_node = child_by_field(func_node, "parameters")
    if params_node is None:
        return []
    names: list[str] = []
    for child in params_node.children:
        if child.type == "identifier":
            names.append(node_text(child, source))
        elif child.type in (
            "typed_parameter",
            "default_parameter",
            "typed_default_parameter",
            "list_splat_pattern",
            "dictionary_splat_pattern",
        ):
            ident = child_by_field(child, "name")
            if ident is not None:
                names.append(node_text(ident, source))
            else:
                # Fallback: first identifier child
                for sub in child.children:
                    if sub.type == "identifier":
                        names.append(node_text(sub, source))
                        break
    return names


def _extract_docstring(func_node: Node, source: bytes) -> str | None:
    """Extract the first string expression statement in a function body as docstring."""
    body = child_by_field(func_node, "body")
    if body is None:
        return None
    for child in body.children:
        if child.type == "expression_statement":
            for sub in child.children:
                if sub.type == "string":
                    text = node_text(sub, source)
                    # Strip quotes
                    if text.startswith(('"""', "'''")):
                        return text[3:-3].strip() or None
                    if text.startswith(('"', "'")):
                        return text[1:-1].strip() or None
                    return text.strip() or None
            break
        if child.type not in ("comment", "expression_statement"):
            break
    return None
