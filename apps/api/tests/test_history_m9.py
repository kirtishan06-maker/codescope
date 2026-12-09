from fastapi.testclient import TestClient

from codescope_api.main import app

client = TestClient(app)


def test_history_list_endpoint():
    response = client.get("/api/v1/history")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_history_create_and_retrieve():
    payload = {
        "repository_name": "m9-integration-test",
        "analysis_data": {
            "files": 3,
            "symbols": 12,
            "summary": "Integration test record",
        },
    }

    created = client.post("/api/v1/history", json=payload)
    assert created.status_code == 201

    record = created.json()
    assert record["repository_name"] == payload["repository_name"]
    assert record["analysis_data"] == payload["analysis_data"]
    assert record["status"] == "completed"

    fetched = client.get(f"/api/v1/history/{record['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == record["id"]


def test_history_missing_record():
    response = client.get("/api/v1/history/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


def test_history_limit_validation():
    response = client.get("/api/v1/history?limit=500")
    assert response.status_code == 422
