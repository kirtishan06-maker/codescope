
"""Conservative import resolution helpers with explicit confidence labels."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath


@dataclass(frozen=True)
class Resolution:
    candidates: tuple[str, ...]
    confidence: str


def normalize_repo_path(path: str) -> str:
    """Normalize a repository-relative path."""
    normalized = str(PurePosixPath(path.replace("\\", "/")))

    while normalized.startswith("./"):
        normalized = normalized[2:]

    if normalized == ".":
        return ""

    return normalized


def resolve_candidates(
    module: str,
    known_files: set[str],
    importer: str,
    language: str,
) -> Resolution:
    """Resolve imports against known inventory paths only."""
    importer = normalize_repo_path(importer)
    candidates: set[str] = set()

    if language.lower() == "python":
        module_path = module.replace(".", "/").lstrip("/")
        base = PurePosixPath(importer).parent

        if module.startswith("."):
            relative_level = len(module) - len(module.lstrip("."))
            module_path = module.lstrip(".").replace(".", "/")

            for _ in range(max(relative_level - 1, 0)):
                base = base.parent

            stem = str(base / module_path).replace("\\", "/")
        else:
            stem = module_path

        stem = normalize_repo_path(stem)

        python_candidates = [
            f"{stem}.py",
            f"{stem}/__init__.py",
        ]

        for candidate in python_candidates:
            if candidate in known_files:
                candidates.add(candidate)

    else:
        base = PurePosixPath(importer).parent
        raw = module

        roots = (
            [PurePosixPath(".")]
            if not raw.startswith(".")
            else [base]
        )

        stem = str((roots[0] / raw).as_posix()).replace("\\", "/")

        while stem.startswith("./"):
            stem = stem[2:]

        extensions = (
            ".ts",
            ".tsx",
            ".js",
            ".jsx",
            ".mjs",
            ".cjs",
        )

        for extension in extensions:
            if stem.endswith(extension):
                if stem in known_files:
                    candidates.add(stem)
            elif stem + extension in known_files:
                candidates.add(stem + extension)

        for index_file in (
            "index.ts",
            "index.tsx",
            "index.js",
            "index.jsx",
        ):
            candidate = f"{stem.rstrip('/')}/{index_file}"

            if candidate in known_files:
                candidates.add(candidate)

    found = tuple(sorted(candidates))

    if len(found) == 1:
        confidence = "exact"
    elif found:
        confidence = "ambiguous"
    else:
        confidence = "unresolved"

    return Resolution(found, confidence)
