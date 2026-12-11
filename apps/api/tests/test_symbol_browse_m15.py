
from pathlib import Path

from fastapi.testclient import TestClient

from codescope_api.core.config import Settings, get_settings
from codescope_api.main import app


def create_repository(tmp_path: Path) -> Path:
    """Create a small Python repository for symbol browsing tests."""

    repository = tmp_path / "sample-repository"
    repository.mkdir()

    (repository / "main.py").write_text(
        """
def alpha():
    return 1


def beta():
    return 2


class Example:
    def method(self):
        return 3
""".strip(),
        encoding="utf-8",
    )

    (repository / "utils.py").write_text(
        """
def helper():
    return True
""".strip(),
        encoding="utf-8",
    )

    return repository


def make_client(workspace: Path) -> TestClient:
    """Create a test client configured with a temporary workspace."""

    settings = Settings(codescope_workspace_root=workspace)

    app.dependency_overrides[get_settings] = lambda: settings

    return TestClient(app)


def test_browse_symbols_returns_paginated_results(tmp_path: Path) -> None:
    repository = create_repository(tmp_path)
    client = make_client(tmp_path)

    try:
        response = client.post(
            "/api/v1/repositories/symbols",
            json={
                "path": str(repository),
                "page": 1,
                "page_size": 2,
            },
        )

        assert response.status_code == 200

        body = response.json()

        assert body["repository"] == repository.name
        assert body["total"] >= 4
        assert body["page"] == 1
        assert body["page_size"] == 2
        assert len(body["results"]) == 2
        assert body["total_pages"] >= 2
    finally:
        app.dependency_overrides.clear()


def test_browse_symbols_query_filter(tmp_path: Path) -> None:
    repository = create_repository(tmp_path)
    client = make_client(tmp_path)

    try:
        response = client.post(
            "/api/v1/repositories/symbols",
            json={
                "path": str(repository),
                "query": "alpha",
            },
        )

        assert response.status_code == 200

        body = response.json()

        assert body["total"] == 1
        assert body["results"][0]["name"] == "alpha"
    finally:
        app.dependency_overrides.clear()


def test_browse_symbols_file_path_filter(tmp_path: Path) -> None:
    repository = create_repository(tmp_path)
    client = make_client(tmp_path)

    try:
        response = client.post(
            "/api/v1/repositories/symbols",
            json={
                "path": str(repository),
                "file_path": "utils.py",
            },
        )

        assert response.status_code == 200

        body = response.json()

        assert body["total"] == 1
        assert body["results"][0]["name"] == "helper"
    finally:
        app.dependency_overrides.clear()


def test_browse_symbols_returns_empty_results_for_unknown_query(
    tmp_path: Path,
) -> None:
    repository = create_repository(tmp_path)
    client = make_client(tmp_path)

    try:
        response = client.post(
            "/api/v1/repositories/symbols",
            json={
                "path": str(repository),
                "query": "does_not_exist",
            },
        )

        assert response.status_code == 200

        body = response.json()

        assert body["total"] == 0
        assert body["total_pages"] == 0
        assert body["results"] == []
    finally:
        app.dependency_overrides.clear()


def test_browse_symbols_page_beyond_results_returns_empty_page(
    tmp_path: Path,
) -> None:
    repository = create_repository(tmp_path)
    client = make_client(tmp_path)

    try:
        response = client.post(
            "/api/v1/repositories/symbols",
            json={
                "path": str(repository),
                "page": 100,
                "page_size": 2,
            },
        )

        assert response.status_code == 200

        body = response.json()

        assert body["total"] >= 4
        assert body["page"] == 100
        assert body["results"] == []
    finally:
        app.dependency_overrides.clear()


def test_browse_symbols_rejects_invalid_page(tmp_path: Path) -> None:
    repository = create_repository(tmp_path)
    client = make_client(tmp_path)

    try:
        response = client.post(
            "/api/v1/repositories/symbols",
            json={
                "path": str(repository),
                "page": 0,
            },
        )

        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_browse_symbols_rejects_invalid_page_size(tmp_path: Path) -> None:
    repository = create_repository(tmp_path)
    client = make_client(tmp_path)

    try:
        response = client.post(
            "/api/v1/repositories/symbols",
            json={
                "path": str(repository),
                "page_size": 201,
            },
        )

        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_browse_symbols_requires_workspace_configuration() -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        codescope_workspace_root=None
    )

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/repositories/symbols",
                json={"path": "C:/some-repository"},
            )

        assert response.status_code == 503
    finally:
        app.dependency_overrides.clear()
