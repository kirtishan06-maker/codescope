
"""Tests for M14 lexical symbol reference search."""

from fastapi.testclient import TestClient

from codescope_api.core.config import Settings
from codescope_api.main import create_app


def _client(workspace):
    return TestClient(
        create_app(
            Settings(
                _env_file=None,
                codescope_workspace_root=workspace,
            )
        )
    )


def test_search_symbol_references_returns_paths_and_lines(tmp_path):
    repo = tmp_path / "sample"
    repo.mkdir()

    (repo / "main.py").write_text(
        "def greet():\n"
        "    return 1\n"
        "\n"
        "greet()\n",
        encoding="utf-8",
    )

    (repo / "helper.ts").write_text(
        "function greet() { return 2; }\n"
        "greet();\n",
        encoding="utf-8",
    )

    response = _client(tmp_path).post(
        "/api/v1/repositories/search-references",
        json={
            "path": str(repo),
            "query": "greet",
            "limit": 20,
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["query"] == "greet"
    assert body["total_matches"] == 4
    assert body["truncated"] is False

    assert {
        item["relative_path"]
        for item in body["references"]
    } == {
        "main.py",
        "helper.ts",
    }

    assert all(item["line"] >= 1 for item in body["references"])
    assert all(item["column"] >= 1 for item in body["references"])
    assert all(item["context"] for item in body["references"])


def test_search_symbol_references_rejects_invalid_identifier(tmp_path):
    repo = tmp_path / "sample"
    repo.mkdir()

    (repo / "main.py").write_text(
        "x = 1\n",
        encoding="utf-8",
    )

    response = _client(tmp_path).post(
        "/api/v1/repositories/search-references",
        json={
            "path": str(repo),
            "query": "bad query",
        },
    )

    assert response.status_code == 422


def test_search_symbol_references_enforces_workspace(tmp_path):
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside"

    workspace.mkdir()
    outside.mkdir()

    (outside / "main.py").write_text(
        "greet()\n",
        encoding="utf-8",
    )

    response = _client(workspace).post(
        "/api/v1/repositories/search-references",
        json={
            "path": str(outside),
            "query": "greet",
        },
    )

    assert response.status_code == 403


def test_search_symbol_references_respects_limit(tmp_path):
    repo = tmp_path / "sample"
    repo.mkdir()

    (repo / "main.py").write_text(
        "greet()\ngreet()\ngreet()\n",
        encoding="utf-8",
    )

    response = _client(tmp_path).post(
        "/api/v1/repositories/search-references",
        json={
            "path": str(repo),
            "query": "greet",
            "limit": 2,
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["total_matches"] == 3
    assert len(body["references"]) == 2
    assert body["truncated"] is True
