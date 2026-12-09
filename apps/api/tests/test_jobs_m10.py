"""Integration tests for persisted analysis jobs."""

from fastapi.testclient import TestClient

from codescope_api.core.config import Settings, get_settings
from codescope_api.main import app

client = TestClient(app)


def test_analysis_job_runs_and_persists_result(tmp_path):
    workspace = tmp_path / "workspace"
    repository = workspace / "sample-repository"
    repository.mkdir(parents=True)
    (repository / "main.py").write_text(
        "def greet():\n    return 'hello'\n",
        encoding="utf-8",
    )

    app.dependency_overrides[get_settings] = lambda: Settings(
        codescope_workspace_root=workspace,
    )

    try:
        created = client.post(
            "/api/v1/jobs",
            json={"path": str(repository)},
        )
        assert created.status_code == 202
        job = created.json()
        assert job["status"] == "queued"
        assert job["repository_name"] == "sample-repository"

        fetched = client.get(job["status_url"])
        assert fetched.status_code == 200
        result = fetched.json()
        assert result["id"] == job["id"]
        assert result["status"] == "completed"
        assert result["analysis_data"]["summary"]["total_files"] >= 1
    finally:
        app.dependency_overrides.pop(get_settings, None)


def test_analysis_job_not_found():
    response = client.get("/api/v1/jobs/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
