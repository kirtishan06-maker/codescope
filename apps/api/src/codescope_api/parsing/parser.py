"""Tree-sitter parser abstraction with error recovery."""

from __future__ import annotations

from dataclasses import dataclass

from tree_sitter import Node, Parser, Tree

from codescope_api.parsing.languages import get_language, is_parseable


@dataclass(slots=True)
class ParseResult:
    """Raw Tree-sitter parse output for a single file."""

    tree: Tree
    source: bytes
    language: str
    has_errors: bool


class TreeSitterParser:
    """
    Thin wrapper around tree-sitter Parser.

    One instance can be reused across files of the same language.
    Parsers are created per-language to keep the Language binding stable.
    """

    def __init__(self) -> None:
        self._parsers: dict[str, Parser] = {}

    def _get_parser(self, language: str) -> Parser:
        if language not in self._parsers:
            lang = get_language(language)
            parser = Parser(lang)
            self._parsers[language] = parser
        return self._parsers[language]

    def parse(self, source: bytes, language: str) -> ParseResult:
        """
        Parse source bytes with Tree-sitter error recovery enabled.

        Never raises on malformed source; callers inspect has_errors / diagnostics.
        """
        if not is_parseable(language):
            raise ValueError(f"Language is not parseable: {language}")

        parser = self._get_parser(language)
        tree = parser.parse(source)
        has_errors = tree.root_node.has_error
        return ParseResult(tree=tree, source=source, language=language, has_errors=has_errors)

    def clear_cache(self) -> None:
        """Drop cached parsers (useful in tests)."""
        self._parsers.clear()


def node_text(node: Node, source: bytes) -> str:
    """Decode the source slice covered by a node."""
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def node_line_range(node: Node) -> tuple[int, int]:
    """Return 1-based inclusive (start_line, end_line) for a node."""
    # tree-sitter rows are 0-based
    return node.start_point[0] + 1, node.end_point[0] + 1


def walk_tree(root: Node) -> list[Node]:
    """Depth-first pre-order traversal returning all nodes."""
    nodes: list[Node] = []
    stack: list[Node] = [root]
    while stack:
        node = stack.pop()
        nodes.append(node)
        # Push children in reverse so left-to-right order is preserved
        for child in reversed(node.children):
            stack.append(child)
    return nodes


def find_error_nodes(root: Node) -> list[Node]:
    """Collect ERROR and MISSING nodes under root."""
    errors: list[Node] = []
    for node in walk_tree(root):
        if node.type == "ERROR" or node.is_missing:
            errors.append(node)
    return errors
