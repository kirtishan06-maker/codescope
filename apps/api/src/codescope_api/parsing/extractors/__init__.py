"""Language-specific symbol and import extractors."""

from codescope_api.parsing.extractors.javascript import JavaScriptExtractor
from codescope_api.parsing.extractors.python import PythonExtractor
from codescope_api.parsing.extractors.typescript import TypeScriptExtractor

__all__ = [
    "JavaScriptExtractor",
    "PythonExtractor",
    "TypeScriptExtractor",
    "get_extractor",
]


def get_extractor(language: str) -> PythonExtractor | JavaScriptExtractor | TypeScriptExtractor:
    """Return the appropriate extractor for a language name."""
    if language == "python":
        return PythonExtractor()
    if language in ("javascript", "jsx"):
        return JavaScriptExtractor(language=language)
    if language in ("typescript", "tsx"):
        return TypeScriptExtractor(language=language)
    raise ValueError(f"No extractor available for language: {language}")
