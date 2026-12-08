"""Unit and API tests for secure local repository inventory ingestion."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from codescope_api.core.config import Settings
from codescope_api.ingestion import (
    IngestionLimitExceededError,
    IngestionLimits,
    InvalidRepositoryRootError,
    RepositoryBoundaryError,
    RepositoryNotFoundError,
    WorkspaceNotConfiguredError,
    scan_repository_inventory,
)
from codescope_api.main import create_app


def _write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_scan_repository_inventory_normal_tree_is_deterministic(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scanner returns sorted POSIX paths, detected languages, and sizes without reading files."""
    repo = tmp_path / "sample-repo"
    _write_file(repo / "src" / "main.py", "print('hello')\n")
    _write_file(repo / "web" / "App.tsx", "export function App() { return null; }\n")
    _write_file(repo / "web" / "utils.ts", "export const x = 1;\n")
    _write_file(repo / "README.md", "# Sample\n")
    _write_file(repo / "assets" / "logo.png", "binary-placeholder")

    def fail_if_read(*_args: object, **_kwargs: object) -> str:
        raise AssertionError("Inventory scanner must not read file contents.")

    monkeypatch.setattr(Path, "read_text", fail_if_read)
    monkeypatch.setattr(Path, "read_bytes", fail_if_read)

    inventory = scan_repository_inventory(repo, allowed_roots=[tmp_path])

    assert inventory.root_name == "sample-repo"
    assert inventory.total_files == 3
    assert [f.relative_path for f in inventory.files] == [
        "src/main.py",
        "web/App.tsx",
        "web/utils.ts",
    ]
    assert [f.language for f in inventory.files] == ["python", "tsx", "typescript"]
    assert all(f.size_bytes > 0 for f in inventory.files)
    assert inventory.total_size_bytes == sum(f.size_bytes for f in inventory.files)
    assert inventory.languages == {"python": 1, "tsx": 1, "typescript": 1}
    assert inventory.skipped.unsupported_extensions == 2


def test_scan_excludes_common_generated_and_vcs_directories(tmp_path: Path) -> None:
    """Excluded directories are pruned before descending into them."""
    repo = tmp_path / "repo"
    _write_file(repo / "app.py", "x = 1\n")
    _write_file(repo / ".git" / "hooks" / "pre-commit.py", "raise SystemExit(1)\n")
    _write_file(repo / "node_modules" / "pkg" / "index.js", "module.exports = {};\n")
    _write_file(repo / ".venv" / "lib" / "site.py", "pass\n")
    _write_file(repo / "__pycache__" / "app.py", "pass\n")
    _write_file(repo / ".next" / "server" / "chunk.js", "pass\n")
    _write_file(repo / "dist" / "bundle.js", "pass\n")

    inventory = scan_repository_inventory(repo, allowed_roots=[tmp_path])

    assert [f.relative_path for f in inventory.files] == ["app.py"]
    assert inventory.skipped.excluded_dirs == 6


def test_scan_rejects_invalid_and_missing_roots(tmp_path: Path) -> None:
    """Missing paths, non-directory files, and empty inputs raise explicit errors."""
    missing = tmp_path / "does-not-exist"
    with pytest.raises(RepositoryNotFoundError):
        scan_repository_inventory(missing, allowed_roots=[tmp_path])

    regular_file = tmp_path / "file.py"
    _write_file(regular_file, "x = 1\n")
    with pytest.raises(InvalidRepositoryRootError):
        scan_repository_inventory(regular_file, allowed_roots=[tmp_path])

    with pytest.raises(InvalidRepositoryRootError):
        scan_repository_inventory("   ", allowed_roots=[tmp_path])

    with pytest.raises(InvalidRepositoryRootError):
        scan_repository_inventory("repo\x00name", allowed_roots=[tmp_path])


def test_scan_enforces_workspace_boundaries_without_existence_oracle(tmp_path: Path) -> None:
    """Paths escaping allowed_roots are rejected even when the outside target does not exist."""
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / "outside-secret"
    outside.mkdir()

    with pytest.raises(RepositoryBoundaryError):
        scan_repository_inventory("../outside-secret", allowed_roots=[workspace])

    with pytest.raises(RepositoryBoundaryError):
        scan_repository_inventory("../outside-missing", allowed_roots=[workspace])

    with pytest.raises(WorkspaceNotConfiguredError):
        scan_repository_inventory(workspace, allowed_roots=[])


def test_scan_skips_symlink_entries_and_boundary_escapes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Entries resolving outside the repository root are skipped safely."""
    repo = tmp_path / "repo"
    _write_file(repo / "src" / "ok.py", "ok = True\n")
    _write_file(repo / "src" / "escaped.py", "secret = True\n")
    outside_target = tmp_path / "outside.py"
    _write_file(outside_target, "secret = True\n")

    original_resolve = Path.resolve

    def mocked_resolve(self: Path, strict: bool = False) -> Path:
        if self.name == "escaped.py":
            return original_resolve(outside_target, strict=strict)
        return original_resolve(self, strict=strict)

    monkeypatch.setattr(Path, "resolve", mocked_resolve)

    inventory = scan_repository_inventory(repo, allowed_roots=[tmp_path])

    assert [f.relative_path for f in inventory.files] == ["src/ok.py"]
    assert inventory.skipped.symlinks == 1


def test_scan_skips_real_os_symlinks_when_supported(tmp_path: Path) -> None:
    """Real OS symlinks to files or directories outside repo root are not followed."""
    repo = tmp_path / "repo"
    _write_file(repo / "main.py", "print(1)\n")
    outside_file = tmp_path / "outside.py"
    _write_file(outside_file, "secret = 1\n")

    symlink_path = repo / "leak.py"
    try:
        symlink_path.symlink_to(outside_file)
    except OSError:
        pytest.skip("OS symlink creation requires elevated privileges on this host.")

    inventory = scan_repository_inventory(repo, allowed_roots=[tmp_path])

    assert [f.relative_path for f in inventory.files] == ["main.py"]
    assert inventory.skipped.symlinks == 1


def test_scan_applies_size_depth_and_fail_fast_count_limits(tmp_path: Path) -> None:
    """Oversized files and excess depth skip; exceeding max_files or max_entries fails fast."""
    repo = tmp_path / "repo"
    _write_file(repo / "small.py", "a = 1\n")
    _write_file(repo / "large.py", "x" * 200)
    _write_file(repo / "level1" / "in_depth.py", "b = 2\n")
    _write_file(repo / "level1" / "level2" / "too_deep.py", "c = 3\n")

    limits = IngestionLimits(
        max_files=5,
        max_file_size_bytes=50,
        max_depth=1,
        max_entries_scanned=50,
    )
    inventory = scan_repository_inventory(repo, limits=limits, allowed_roots=[tmp_path])

    assert [f.relative_path for f in inventory.files] == ["level1/in_depth.py", "small.py"]
    assert inventory.skipped.oversized_files == 1
    assert inventory.skipped.depth_exceeded == 1

    with pytest.raises(IngestionLimitExceededError, match="max"):
        scan_repository_inventory(
            repo,
            limits=IngestionLimits(max_files=1, max_file_size_bytes=50, max_depth=1),
            allowed_roots=[tmp_path],
        )

    with pytest.raises(IngestionLimitExceededError, match="scanned entries"):
        scan_repository_inventory(
            repo,
            limits=IngestionLimits(max_entries_scanned=2),
            allowed_roots=[tmp_path],
        )


def test_scan_handles_vanished_and_unreadable_subdirectories_safely(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Race conditions and permission errors on nested directories do not crash scanning."""
    repo = tmp_path / "repo"
    _write_file(repo / "ok.py", "x = 1\n")
    blocked_dir = repo / "blocked"
    blocked_dir.mkdir()
    vanished_dir = repo / "vanished"
    vanished_dir.mkdir()

    real_scandir = os.scandir

    def flaky_scandir(path: os.PathLike[str] | str = ".") -> object:
        if Path(path) == blocked_dir:
            raise PermissionError("Access denied")
        if Path(path) == vanished_dir:
            raise FileNotFoundError("Disappeared")
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", flaky_scandir)

    inventory = scan_repository_inventory(repo, allowed_roots=[tmp_path])

    assert [f.relative_path for f in inventory.files] == ["ok.py"]
    assert inventory.skipped.permission_errors == 1
    assert inventory.skipped.vanished_entries == 1


def test_inventory_endpoint_requires_configured_workspace_root(tmp_path: Path) -> None:
    """API rejects inventory requests with 503 when CODESCOPE_WORKSPACE_ROOT is unset."""
    settings = Settings(_env_file=None, codescope_workspace_root=None)
    client = TestClient(create_app(settings=settings))

    response = client.post("/api/v1/repositories/inventory", json={"path": str(tmp_path)})

    assert response.status_code == 503
    assert "not configured" in response.json()["detail"].lower()


def test_inventory_endpoint_end_to_end_and_error_redaction(tmp_path: Path) -> None:
    """API scans repos inside workspace root and never exposes host paths in errors."""
    workspace = tmp_path / "secret-workspace-host-path"
    repo = workspace / "demo-service"
    _write_file(repo / "main.py", "def run() -> None:\n    pass\n")
    _write_file(repo / "helper.ts", "export const ok = true;\n")
    _write_file(workspace / "not-a-dir.py", "x = 1\n")

    settings = Settings(
        _env_file=None,
        codescope_workspace_root=workspace,
        ingestion_max_files=10,
    )
    client = TestClient(create_app(settings=settings))

    ok_relative = client.post("/api/v1/repositories/inventory", json={"path": "demo-service"})
    assert ok_relative.status_code == 200
    body = ok_relative.json()
    assert body["root_name"] == "demo-service"
    assert body["total_files"] == 2
    assert body["languages"] == {"python": 1, "typescript": 1}

    traversal = client.post("/api/v1/repositories/inventory", json={"path": "../outside"})
    assert traversal.status_code == 403
    assert str(workspace) not in traversal.json()["detail"]

    missing = client.post("/api/v1/repositories/inventory", json={"path": "missing-repo"})
    assert missing.status_code == 404
    assert str(workspace) not in missing.json()["detail"]

    not_dir = client.post("/api/v1/repositories/inventory", json={"path": "not-a-dir.py"})
    assert not_dir.status_code == 400
    assert str(workspace) not in not_dir.json()["detail"]

    strict_limit_settings = Settings(
        _env_file=None,
        codescope_workspace_root=workspace,
        ingestion_max_files=1,
    )
    limited_client = TestClient(create_app(settings=strict_limit_settings))
    too_many = limited_client.post("/api/v1/repositories/inventory", json={"path": "demo-service"})
    assert too_many.status_code == 413
    assert str(workspace) not in too_many.json()["detail"]
