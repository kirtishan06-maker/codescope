"""Parsing service that integrates secure inventory with Tree-sitter analysis."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from codescope_api.ingestion.models import DiscoveredFile, IngestionLimits
from codescope_api.ingestion.scanner import scan_repository_inventory
from codescope_api.parsing.extractors import get_extractor
from codescope_api.parsing.extractors.base import diagnostics_from_errors
from codescope_api.parsing.languages import is_parseable
from codescope_api.parsing.models import (
    AnalysisSummary,
    FileAnalysis,
    ParseDiagnostic,
    ParseSeverity,
    RepositoryAnalysis,
)
from codescope_api.parsing.parser import TreeSitterParser


class ParsingService:
    """
    Orchestrates safe repository inventory + Tree-sitter parsing.

    Never executes repository code. Uses the existing secure scanner for
    path containment, size limits, and symlink protection.
    """

    def __init__(self, parser: TreeSitterParser | None = None) -> None:
        self._parser = parser or TreeSitterParser()

    def analyze_repository(
        self,
        path: str | Path,
        *,
        limits: IngestionLimits | None = None,
        allowed_roots: Sequence[str | Path] | None = None,
        languages: Sequence[str] | None = None,
    ) -> RepositoryAnalysis:
        """
        Inventory a repository then parse each supported source file.

        Malformed files produce diagnostics and do not abort the whole run.
        """
        inventory = scan_repository_inventory(
            path,
            limits=limits,
            allowed_roots=allowed_roots,
        )

        language_filter: set[str] | None = (
            {lang.lower() for lang in languages} if languages is not None else None
        )

        # Resolve the real root for reading file contents (still inside workspace).
        resolved_root = _resolve_inventory_root(path, allowed_roots)

        file_analyses: list[FileAnalysis] = []
        all_diagnostics: list[ParseDiagnostic] = []
        symbol_kind_counter: Counter[str] = Counter()
        language_counter: Counter[str] = Counter()
        analyzed = 0
        skipped = 0
        syntax_error_files = 0

        for discovered in inventory.files:
            if language_filter is not None and discovered.language not in language_filter:
                skipped += 1
                continue
            if not is_parseable(discovered.language):
                skipped += 1
                continue

            analysis = self._analyze_file(resolved_root, discovered)
            file_analyses.append(analysis)
            analyzed += 1
            language_counter[discovered.language] += 1

            for sym in analysis.symbols:
                symbol_kind_counter[sym.kind.value] += 1

            if analysis.diagnostics:
                all_diagnostics.extend(analysis.diagnostics)
            if analysis.has_syntax_errors:
                syntax_error_files += 1

        # Deterministic ordering
        file_analyses.sort(key=lambda f: f.relative_path)

        summary = AnalysisSummary(
            total_files=inventory.total_files,
            analyzed_files=analyzed,
            skipped_files=skipped + (inventory.total_files - analyzed - skipped),
            total_symbols=sum(len(f.symbols) for f in file_analyses),
            total_imports=sum(len(f.imports) for f in file_analyses),
            total_diagnostics=len(all_diagnostics),
            files_with_syntax_errors=syntax_error_files,
            languages=dict(sorted(language_counter.items())),
            symbol_kinds=dict(sorted(symbol_kind_counter.items())),
        )

        return RepositoryAnalysis(
            root_name=inventory.root_name,
            files=file_analyses,
            summary=summary,
            diagnostics=all_diagnostics,
        )

    def analyze_source(
        self,
        source: bytes | str,
        *,
        language: str,
        relative_path: str = "<memory>",
    ) -> FileAnalysis:
        """Parse an in-memory source buffer (primarily for tests)."""
        if isinstance(source, str):
            source_bytes = source.encode("utf-8")
        else:
            source_bytes = source

        discovered = DiscoveredFile(
            relative_path=relative_path,
            language=language,
            size_bytes=len(source_bytes),
        )
        return self._analyze_bytes(source_bytes, discovered)

    def _analyze_file(self, root: Path, discovered: DiscoveredFile) -> FileAnalysis:
        file_path = root / discovered.relative_path
        try:
            # Read as binary then decode with replacement to tolerate encoding issues.
            raw = file_path.read_bytes()
        except OSError as exc:
            diagnostic = ParseDiagnostic(
                relative_path=discovered.relative_path,
                language=discovered.language,
                severity=ParseSeverity.ERROR,
                message=f"Failed to read file: {exc}",
                code="read_error",
            )
            return FileAnalysis(
                relative_path=discovered.relative_path,
                language=discovered.language,
                size_bytes=discovered.size_bytes,
                diagnostics=[diagnostic],
                parse_ok=False,
            )

        return self._analyze_bytes(raw, discovered)

    def _analyze_bytes(self, source: bytes, discovered: DiscoveredFile) -> FileAnalysis:
        relative_path = discovered.relative_path
        language = discovered.language

        try:
            # Normalize to UTF-8 with replacement so Tree-sitter always gets valid bytes.
            text = source.decode("utf-8", errors="replace")
            source_bytes = text.encode("utf-8")
        except Exception as exc:  # noqa: BLE001,S110
            return FileAnalysis(
                relative_path=relative_path,
                language=language,
                size_bytes=discovered.size_bytes,
                diagnostics=[
                    ParseDiagnostic(
                        relative_path=relative_path,
                        language=language,
                        severity=ParseSeverity.ERROR,
                        message=f"Encoding error: {exc}",
                        code="encoding_error",
                    )
                ],
                parse_ok=False,
            )

        if not source_bytes.strip():
            # Empty file — valid, no symbols.
            return FileAnalysis(
                relative_path=relative_path,
                language=language,
                size_bytes=discovered.size_bytes,
                parse_ok=True,
            )

        try:
            parse_result = self._parser.parse(source_bytes, language)
        except Exception as exc:  # noqa: BLE001,S110
            return FileAnalysis(
                relative_path=relative_path,
                language=language,
                size_bytes=discovered.size_bytes,
                diagnostics=[
                    ParseDiagnostic(
                        relative_path=relative_path,
                        language=language,
                        severity=ParseSeverity.ERROR,
                        message=f"Parser failure: {exc}",
                        code="parser_error",
                    )
                ],
                parse_ok=False,
            )

        diagnostics = diagnostics_from_errors(
            parse_result.tree, source_bytes, relative_path, language
        )

        symbols = []
        imports = []
        try:
            extractor = get_extractor(language)
            symbols = extractor.extract_symbols(parse_result.tree, source_bytes, relative_path)
            imports = extractor.extract_imports(parse_result.tree, source_bytes, relative_path)
        except Exception as exc:  # noqa: BLE001,S110
            diagnostics.append(
                ParseDiagnostic(
                    relative_path=relative_path,
                    language=language,
                    severity=ParseSeverity.ERROR,
                    message=f"Extraction failure: {exc}",
                    code="extraction_error",
                )
            )

        # Deterministic ordering
        symbols.sort(key=lambda s: (s.start_line, s.qualified_name))
        imports.sort(key=lambda i: (i.start_line, i.module, ",".join(i.names)))

        return FileAnalysis(
            relative_path=relative_path,
            language=language,
            size_bytes=discovered.size_bytes,
            symbols=symbols,
            imports=imports,
            diagnostics=diagnostics,
            parse_ok=True,
            has_syntax_errors=parse_result.has_errors or bool(diagnostics),
        )


def _resolve_inventory_root(
    path: str | Path,
    allowed_roots: Sequence[str | Path] | None,
) -> Path:
    """
    Resolve the absolute repository root that the scanner would have accepted.

    This reuses the same boundary rules by relying on the scanner having already
    validated the path; we only need a readable Path for file contents.
    """
    candidate = Path(str(path).strip())
    roots = list(allowed_roots) if allowed_roots else []
    if not candidate.is_absolute() and len(roots) == 1:
        candidate = Path(str(roots[0])) / candidate
    return candidate.resolve(strict=False)
