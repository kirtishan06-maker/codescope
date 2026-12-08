"""Safe, deterministic local repository directory scanner."""

import os
import stat
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from codescope_api.ingestion.exceptions import (
    IngestionLimitExceededError,
    InvalidRepositoryRootError,
    RepositoryBoundaryError,
    RepositoryNotFoundError,
    WorkspaceNotConfiguredError,
)
from codescope_api.ingestion.languages import EXCLUDED_DIRS, detect_language
from codescope_api.ingestion.models import (
    DiscoveredFile,
    IngestionLimits,
    InventorySkipStats,
    RepositoryInventory,
)


def _validate_raw_path(raw_path: str | Path) -> Path:
    text = str(raw_path).strip()
    if not text or "\x00" in text:
        raise InvalidRepositoryRootError("Repository path must be a non-empty valid path.")
    return Path(text)


def _resolve_allowed_roots(allowed_roots: Sequence[str | Path]) -> list[Path]:
    if not allowed_roots:
        raise WorkspaceNotConfiguredError("Repository workspace root is not configured.")

    resolved_roots: list[Path] = []
    for raw_root in allowed_roots:
        text = str(raw_root).strip()
        if not text or "\x00" in text:
            raise WorkspaceNotConfiguredError("Configured workspace root is invalid.")
        try:
            resolved = Path(text).resolve(strict=True)
        except OSError as exc:
            raise WorkspaceNotConfiguredError("Configured workspace root is unavailable.") from exc
        if not resolved.is_dir():
            raise WorkspaceNotConfiguredError("Configured workspace root is not a directory.")
        resolved_roots.append(resolved)
    return resolved_roots


def _is_within_any(path: Path, roots: Sequence[Path]) -> bool:
    return any(path.is_relative_to(root) for root in roots)


def _resolve_repository_root(
    candidate: Path,
    resolved_allowed_roots: list[Path] | None,
) -> Path:
    if resolved_allowed_roots is not None:
        if not candidate.is_absolute():
            if len(resolved_allowed_roots) != 1:
                raise InvalidRepositoryRootError(
                    "Relative repository paths require a single configured workspace root."
                )
            candidate = resolved_allowed_roots[0] / candidate

        # Check the normalized target before strict resolution to avoid probing existence
        # of paths outside the configured workspace boundary.
        try:
            unstrict_target = candidate.resolve(strict=False)
        except OSError as exc:
            raise InvalidRepositoryRootError(
                "Requested repository path could not be normalized."
            ) from exc

        if not _is_within_any(unstrict_target, resolved_allowed_roots):
            raise RepositoryBoundaryError(
                "Requested repository path is outside the allowed workspace boundary."
            )

    try:
        resolved_root = candidate.resolve(strict=True)
    except FileNotFoundError as exc:
        raise RepositoryNotFoundError("Requested repository directory does not exist.") from exc
    except PermissionError as exc:
        raise InvalidRepositoryRootError(
            "Requested repository directory is not accessible."
        ) from exc
    except OSError as exc:
        raise InvalidRepositoryRootError(
            "Requested repository path could not be resolved."
        ) from exc

    if resolved_allowed_roots is not None and not _is_within_any(
        resolved_root, resolved_allowed_roots
    ):
        raise RepositoryBoundaryError(
            "Requested repository path is outside the allowed workspace boundary."
        )

    try:
        is_dir = resolved_root.is_dir()
    except OSError as exc:
        raise InvalidRepositoryRootError(
            "Requested repository path could not be inspected."
        ) from exc

    if not is_dir:
        raise InvalidRepositoryRootError("Requested repository path is not a directory.")

    return resolved_root


def _is_symlink_or_reparse(entry: os.DirEntry[str], entry_stat: os.stat_result) -> bool:
    try:
        if entry.is_symlink():
            return True
    except OSError:
        return True

    is_junction = getattr(os.path, "isjunction", None)
    if callable(is_junction):
        try:
            if bool(is_junction(entry.path)):
                return True
        except OSError:
            return True

    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    file_attrs = getattr(entry_stat, "st_file_attributes", 0)
    return bool(reparse_flag and (file_attrs & reparse_flag))


def scan_repository_inventory(
    root_path: str | Path,
    *,
    limits: IngestionLimits | None = None,
    allowed_roots: Sequence[str | Path] | None = None,
) -> RepositoryInventory:
    """Safely walk a local repository directory and return a deterministic file inventory."""
    active_limits = limits or IngestionLimits()
    candidate = _validate_raw_path(root_path)
    resolved_allowed_roots = (
        _resolve_allowed_roots(allowed_roots) if allowed_roots is not None else None
    )
    resolved_root = _resolve_repository_root(candidate, resolved_allowed_roots)

    try:
        root_stat = resolved_root.stat()
    except OSError as exc:
        raise InvalidRepositoryRootError("Requested repository directory is not readable.") from exc

    visited_dirs: set[tuple[int, int]] = set()
    if root_stat.st_ino != 0:
        visited_dirs.add((root_stat.st_dev, root_stat.st_ino))

    discovered_files: list[DiscoveredFile] = []
    skipped = InventorySkipStats()
    entries_scanned = 0
    stack: list[tuple[Path, int]] = [(resolved_root, 0)]

    while stack:
        current_dir, depth = stack.pop()

        try:
            with os.scandir(current_dir) as dir_iter:
                entries = sorted(dir_iter, key=lambda item: item.name)
        except FileNotFoundError:
            if current_dir == resolved_root:
                raise RepositoryNotFoundError(
                    "Requested repository directory no longer exists."
                ) from None
            skipped.vanished_entries += 1
            continue
        except (PermissionError, NotADirectoryError, OSError) as exc:
            if current_dir == resolved_root:
                raise InvalidRepositoryRootError(
                    "Requested repository directory is not readable."
                ) from exc
            skipped.permission_errors += 1
            continue

        subdirs_to_visit: list[tuple[Path, int]] = []

        for entry in entries:
            entries_scanned += 1
            if entries_scanned > active_limits.max_entries_scanned:
                raise IngestionLimitExceededError(
                    f"Repository exceeds maximum scanned entries limit "
                    f"({active_limits.max_entries_scanned})."
                )

            try:
                entry_stat = entry.stat(follow_symlinks=False)
            except FileNotFoundError:
                skipped.vanished_entries += 1
                continue
            except (PermissionError, OSError):
                skipped.permission_errors += 1
                continue

            if _is_symlink_or_reparse(entry, entry_stat):
                skipped.symlinks += 1
                continue

            entry_path = Path(entry.path)
            try:
                resolved_entry = entry_path.resolve(strict=True)
            except FileNotFoundError:
                skipped.vanished_entries += 1
                continue
            except (PermissionError, OSError):
                skipped.permission_errors += 1
                continue

            if not resolved_entry.is_relative_to(resolved_root):
                skipped.symlinks += 1
                continue

            mode = entry_stat.st_mode
            if stat.S_ISDIR(mode):
                if entry.name in EXCLUDED_DIRS:
                    skipped.excluded_dirs += 1
                    continue

                if depth + 1 > active_limits.max_depth:
                    skipped.depth_exceeded += 1
                    continue

                if entry_stat.st_ino != 0:
                    dir_id = (entry_stat.st_dev, entry_stat.st_ino)
                    if dir_id in visited_dirs:
                        skipped.symlinks += 1
                        continue
                    visited_dirs.add(dir_id)

                subdirs_to_visit.append((entry_path, depth + 1))
                continue

            if not stat.S_ISREG(mode):
                continue

            language = detect_language(entry.name)
            if language is None:
                skipped.unsupported_extensions += 1
                continue

            size_bytes = entry_stat.st_size
            if size_bytes > active_limits.max_file_size_bytes:
                skipped.oversized_files += 1
                continue

            if len(discovered_files) + 1 > active_limits.max_files:
                raise IngestionLimitExceededError(
                    f"Repository exceeds maximum supported files limit ({active_limits.max_files})."
                )

            relative_path = entry_path.relative_to(resolved_root).as_posix()
            discovered_files.append(
                DiscoveredFile(
                    relative_path=relative_path,
                    language=language,
                    size_bytes=size_bytes,
                )
            )

        for subdir in reversed(subdirs_to_visit):
            stack.append(subdir)

    discovered_files.sort(key=lambda item: item.relative_path)
    language_counts = Counter(item.language for item in discovered_files)

    return RepositoryInventory(
        root_name=resolved_root.name,
        total_files=len(discovered_files),
        total_size_bytes=sum(item.size_bytes for item in discovered_files),
        languages=dict(sorted(language_counts.items())),
        files=discovered_files,
        skipped=skipped,
    )
