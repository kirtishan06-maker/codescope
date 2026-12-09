"""JavaScript / JSX symbol and import extraction using Tree-sitter."""

from __future__ import annotations

from tree_sitter import Node, Tree

from codescope_api.parsing.extractors.base import child_by_field, qualified_name
from codescope_api.parsing.models import ImportKind, ImportStatement, Symbol, SymbolKind
from codescope_api.parsing.parser import node_line_range, node_text, walk_tree


class JavaScriptExtractor:
    """Extract symbols and imports from JavaScript / JSX source."""

    def __init__(self, language: str = "javascript") -> None:
        self.language = language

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

        self._collect_symbols(
            tree.root_node,
            source,
            relative_path,
            parent_parts=[module_name],
            symbols=symbols,
            exported_names=_collect_exported_names(tree.root_node, source),
        )
        return symbols

    def _collect_symbols(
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
            # class Foo / export class Foo
            if child.type == "class_declaration":
                self._handle_class(
                    child, source, relative_path, parent_parts, symbols, exported_names
                )
                continue

            if child.type == "export_statement":
                # export class / export function / export const
                for sub in child.children:
                    if sub.type == "class_declaration":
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

            # Recurse into blocks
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
            ):
                self._collect_symbols(
                    child,
                    source,
                    relative_path,
                    parent_parts,
                    symbols,
                    exported_names,
                    inside_class=inside_class,
                )

    def _handle_class(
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
        is_exported = force_exported or name in exported_names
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
                is_exported=is_exported,
            )
        )
        body = child_by_field(node, "body")
        if body is not None:
            self._collect_symbols(
                body,
                source,
                relative_path,
                [*parent_parts, name],
                symbols,
                exported_names,
                inside_class=name,
            )

    def _handle_function(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
        parent_parts: list[str],
        symbols: list[Symbol],
        exported_names: set[str] | None = None,
        *,
        force_exported: bool = False,
    ) -> None:
        name_node = child_by_field(node, "name")
        if name_node is None:
            return
        name = node_text(name_node, source)
        qname = qualified_name([*parent_parts, name])
        start, end = node_line_range(node)
        is_async = any(c.type == "async" for c in node.children)
        if force_exported:
            is_exported = True
        elif exported_names is not None:
            is_exported = name in exported_names
        else:
            is_exported = False
        params = _extract_js_parameters(node, source)
        symbols.append(
            Symbol(
                name=name,
                qualified_name=qname,
                kind=SymbolKind.FUNCTION,
                language=self.language,
                relative_path=relative_path,
                start_line=start,
                end_line=end,
                parent_qualified_name=qualified_name(parent_parts) or None,
                is_exported=is_exported,
                is_async=is_async,
                parameters=params,
            )
        )

    def _handle_lexical(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
        parent_parts: list[str],
        symbols: list[Symbol],
        exported_names: set[str] | None = None,
        *,
        force_exported: bool = False,
    ) -> None:
        """Extract top-level const/let arrow functions and function expressions."""
        for declarator in node.children:
            if declarator.type != "variable_declarator":
                continue
            name_node = child_by_field(declarator, "name")
            value_node = child_by_field(declarator, "value")
            if name_node is None or value_node is None:
                continue
            if value_node.type not in (
                "arrow_function",
                "function_expression",
                "generator_function",
            ):
                continue
            name = node_text(name_node, source)
            qname = qualified_name([*parent_parts, name])
            start, end = node_line_range(declarator)
            is_async = any(c.type == "async" for c in value_node.children)
            if force_exported:
                is_exported = True
            elif exported_names is not None:
                is_exported = name in exported_names
            else:
                is_exported = False
            params = _extract_js_parameters(value_node, source)
            symbols.append(
                Symbol(
                    name=name,
                    qualified_name=qname,
                    kind=SymbolKind.FUNCTION,
                    language=self.language,
                    relative_path=relative_path,
                    start_line=start,
                    end_line=end,
                    parent_qualified_name=qualified_name(parent_parts) or None,
                    is_exported=is_exported,
                    is_async=is_async,
                    parameters=params,
                )
            )

    def extract_imports(
        self,
        tree: Tree,
        source: bytes,
        relative_path: str,
    ) -> list[ImportStatement]:
        imports: list[ImportStatement] = []
        for node in walk_tree(tree.root_node):
            if node.type == "import_statement":
                imports.extend(self._parse_import(node, source, relative_path))
            elif node.type == "call_expression":
                # require(...) or dynamic import()
                dynamic = self._parse_dynamic_import(node, source, relative_path)
                if dynamic:
                    imports.append(dynamic)
        return imports

    def _parse_import(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
    ) -> list[ImportStatement]:
        start, end = node_line_range(node)
        source_node = child_by_field(node, "source")
        module = ""
        if source_node is not None:
            raw = node_text(source_node, source)
            module = raw.strip("'\"")

        is_relative = module.startswith(".")
        is_type_only = any(
            c.type == "type" or node_text(c, source) == "type" for c in node.children
        )

        # Side-effect: import "mod"
        clause = child_by_field(node, "clause") or next(
            (c for c in node.children if c.type == "import_clause"), None
        )
        if clause is None and module:
            return [
                ImportStatement(
                    module=module,
                    names=[],
                    kind=ImportKind.SIDE_EFFECT,
                    language=self.language,
                    relative_path=relative_path,
                    start_line=start,
                    end_line=end,
                    is_relative=is_relative,
                    is_type_only=is_type_only,
                )
            ]

        results: list[ImportStatement] = []
        if clause is not None:
            # Default import: import Foo from "mod"
            default = child_by_field(clause, "default") or next(
                (c for c in clause.children if c.type == "identifier"), None
            )
            if default is not None and default.type == "identifier":
                results.append(
                    ImportStatement(
                        module=module,
                        names=[node_text(default, source)],
                        kind=ImportKind.DEFAULT,
                        language=self.language,
                        relative_path=relative_path,
                        start_line=start,
                        end_line=end,
                        is_relative=is_relative,
                        is_type_only=is_type_only,
                    )
                )

            # Namespace: import * as ns from "mod"
            for child in clause.children:
                if child.type == "namespace_import":
                    alias_node = child_by_field(child, "name") or next(
                        (c for c in child.children if c.type == "identifier"), None
                    )
                    alias = node_text(alias_node, source) if alias_node else None
                    results.append(
                        ImportStatement(
                            module=module,
                            names=["*"],
                            alias=alias,
                            kind=ImportKind.NAMESPACE,
                            language=self.language,
                            relative_path=relative_path,
                            start_line=start,
                            end_line=end,
                            is_relative=is_relative,
                            is_type_only=is_type_only,
                        )
                    )

                if child.type == "named_imports":
                    names: list[str] = []
                    for spec in child.children:
                        if spec.type == "import_specifier":
                            name_node = child_by_field(spec, "name")
                            if name_node is not None:
                                names.append(node_text(name_node, source))
                    if names:
                        results.append(
                            ImportStatement(
                                module=module,
                                names=names,
                                kind=ImportKind.NAMED,
                                language=self.language,
                                relative_path=relative_path,
                                start_line=start,
                                end_line=end,
                                is_relative=is_relative,
                                is_type_only=is_type_only,
                            )
                        )

        if not results and module:
            results.append(
                ImportStatement(
                    module=module,
                    names=[],
                    kind=ImportKind.SIDE_EFFECT,
                    language=self.language,
                    relative_path=relative_path,
                    start_line=start,
                    end_line=end,
                    is_relative=is_relative,
                    is_type_only=is_type_only,
                )
            )
        return results

    def _parse_dynamic_import(
        self,
        node: Node,
        source: bytes,
        relative_path: str,
    ) -> ImportStatement | None:
        func = child_by_field(node, "function")
        if func is None:
            return None
        func_text = node_text(func, source)
        if func_text not in ("import", "require"):
            return None
        args = child_by_field(node, "arguments")
        if args is None or not args.children:
            return None
        # First string argument
        for arg in args.children:
            if arg.type == "string":
                module = node_text(arg, source).strip("'\"")
                start, end = node_line_range(node)
                return ImportStatement(
                    module=module,
                    names=[],
                    kind=ImportKind.DYNAMIC,
                    language=self.language,
                    relative_path=relative_path,
                    start_line=start,
                    end_line=end,
                    is_relative=module.startswith("."),
                )
        return None


def _module_name_from_path(relative_path: str) -> str:
    path = relative_path.replace("\\", "/")
    for ext in (".tsx", ".ts", ".jsx", ".js", ".mjs", ".cjs", ".mts", ".cts"):
        if path.endswith(ext):
            path = path[: -len(ext)]
            break
    return path.replace("/", ".") or "index"


def _collect_exported_names(root: Node, source: bytes) -> set[str]:
    """Collect identifiers that appear in export statements."""
    names: set[str] = set()
    for node in walk_tree(root):
        if node.type == "export_statement":
            for child in node.children:
                if child.type in (
                    "function_declaration",
                    "class_declaration",
                    "generator_function_declaration",
                ):
                    name_node = child_by_field(child, "name")
                    if name_node:
                        names.add(node_text(name_node, source))
                elif child.type == "lexical_declaration":
                    for decl in child.children:
                        if decl.type == "variable_declarator":
                            n = child_by_field(decl, "name")
                            if n:
                                names.add(node_text(n, source))
                elif child.type == "export_clause":
                    for spec in child.children:
                        if spec.type == "export_specifier":
                            n = child_by_field(spec, "name")
                            if n:
                                names.add(node_text(n, source))
    return names


def _extract_js_parameters(func_node: Node, source: bytes) -> list[str]:
    params_node = child_by_field(func_node, "parameters")
    if params_node is None:
        # arrow function may use a single identifier parameter
        for child in func_node.children:
            if child.type == "identifier":
                return [node_text(child, source)]
        return []
    names: list[str] = []
    for child in params_node.children:
        if child.type == "identifier":
            names.append(node_text(child, source))
        elif child.type in ("assignment_pattern", "rest_pattern", "object_pattern"):
            for sub in child.children:
                if sub.type == "identifier":
                    names.append(node_text(sub, source))
                    break
    return names
