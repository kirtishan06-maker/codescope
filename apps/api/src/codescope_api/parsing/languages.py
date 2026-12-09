"""Tree-sitter language registry for languages supported by the parsing subsystem."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

# Languages we actively parse in Milestone 5.
PARSEABLE_LANGUAGES: frozenset[str] = frozenset(
    {
        "python",
        "javascript",
        "typescript",
        "tsx",
        "jsx",
    }
)

# Map inventory language names to the Tree-sitter grammar package key.
LANGUAGE_TO_GRAMMAR: dict[str, str] = {
    "python": "python",
    "javascript": "javascript",
    "jsx": "javascript",
    "typescript": "typescript",
    "tsx": "tsx",
}


@dataclass(frozen=True, slots=True)
class LanguageConfig:
    """Configuration for a single parseable language."""

    name: str
    grammar_key: str
    extensions: frozenset[str]


LANGUAGE_CONFIGS: dict[str, LanguageConfig] = {
    "python": LanguageConfig(
        name="python",
        grammar_key="python",
        extensions=frozenset({".py", ".pyi"}),
    ),
    "javascript": LanguageConfig(
        name="javascript",
        grammar_key="javascript",
        extensions=frozenset({".js", ".mjs", ".cjs"}),
    ),
    "jsx": LanguageConfig(
        name="jsx",
        grammar_key="javascript",
        extensions=frozenset({".jsx"}),
    ),
    "typescript": LanguageConfig(
        name="typescript",
        grammar_key="typescript",
        extensions=frozenset({".ts", ".mts", ".cts"}),
    ),
    "tsx": LanguageConfig(
        name="tsx",
        grammar_key="tsx",
        extensions=frozenset({".tsx"}),
    ),
}


def is_parseable(language: str) -> bool:
    """Return True if the language is supported by the Tree-sitter parsing subsystem."""
    return language in PARSEABLE_LANGUAGES


@lru_cache(maxsize=8)
def load_language(grammar_key: str) -> Any:
    """
    Lazily load and cache a Tree-sitter Language object.

    Raises ImportError / RuntimeError if the grammar package is missing or broken.
    """
    if grammar_key == "python":
        import tree_sitter_python as tsp
        from tree_sitter import Language

        return Language(tsp.language())

    if grammar_key == "javascript":
        import tree_sitter_javascript as tsjs
        from tree_sitter import Language

        return Language(tsjs.language())

    if grammar_key == "typescript":
        import tree_sitter_typescript as tsts
        from tree_sitter import Language

        return Language(tsts.language_typescript())

    if grammar_key == "tsx":
        import tree_sitter_typescript as tsts
        from tree_sitter import Language

        return Language(tsts.language_tsx())

    raise ValueError(f"Unsupported Tree-sitter grammar key: {grammar_key}")


def get_language(language: str) -> Any:
    """Return the Tree-sitter Language for an inventory language name."""
    config = LANGUAGE_CONFIGS.get(language)
    if config is None:
        raise ValueError(f"Language is not parseable: {language}")
    return load_language(config.grammar_key)
