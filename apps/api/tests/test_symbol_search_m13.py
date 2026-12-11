from fastapi.testclient import TestClient

from codescope_api.core.config import Settings
from codescope_api.main import create_app


def test_symbol_search_returns_matching_symbols(tmp_path):
    repo = tmp_path / "sample"
    repo.mkdir()

    (repo / "service.py").write_text(
        "class UserService:\n"
        "    def create_user(self):\n"
        "        pass\n"
        "\n"
        "def create_account():\n"
        "    pass\n",
        encoding="utf-8",
    )

    client = TestClient(
        create_app(Settings(_env_file=None, codescope_workspace_root=tmp_path))
    )

    response = client.post(
        "/api/v1/repositories/search-symbols",
        json={"path": str(repo), "query": "create"},
    )

    assert response.status_code == 200
    body = response.json()

    assert body["total_matches"] >= 2
    names = {symbol["name"] for symbol in body["results"]}
    assert "create_user" in names
    assert "create_account" in names


def test_symbol_search_exact_match(tmp_path):
    repo = tmp_path / "sample"
    repo.mkdir()

    (repo / "main.py").write_text(
        "def create_user():\n    pass\n"
        "def create_users():\n    pass\n",
        encoding="utf-8",
    )

    client = TestClient(
        create_app(Settings(_env_file=None, codescope_workspace_root=tmp_path))
    )

    response = client.post(
        "/api/v1/repositories/search-symbols",
        json={
            "path": str(repo),
            "query": "create_user",
            "exact": True,
        },
    )

    assert response.status_code == 200
    names = {symbol["name"] for symbol in response.json()["results"]}
    assert "create_user" in names
    assert "create_users" not in names


def test_symbol_search_rejects_workspace_escape(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.py").write_text("def secret(): pass", encoding="utf-8")

    client = TestClient(
        create_app(Settings(_env_file=None, codescope_workspace_root=workspace))
    )

    response = client.post(
        "/api/v1/repositories/search-symbols",
        json={"path": str(outside), "query": "secret"},
    )

    assert response.status_code == 403


def test_symbol_search_limit_validation(tmp_path):
    client = TestClient(
        create_app(Settings(_env_file=None, codescope_workspace_root=tmp_path))
    )

    response = client.post(
        "/api/v1/repositories/search-symbols",
        json={"path": ".", "query": "abc", "limit": 1000},
    )

    assert response.status_code == 422