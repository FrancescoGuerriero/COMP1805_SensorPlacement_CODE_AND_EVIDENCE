"""API contract smoke tests against archived repo files."""
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["mode"] == "archived-evidence"

def test_topologies():
    response = client.get("/api/topologies")
    assert response.status_code == 200
    assert any(item["id"] == "Abilene_derived" for item in response.json())
    graph = client.get("/api/topologies/Abilene_derived").json()
    assert len(graph["nodes"]) == 11
    assert len(graph["edges"]) == 14

def test_path_traversal_rejected():
    assert client.get("/api/topologies/%2E%2E").status_code in (400, 404)
    assert client.get("/api/experiments/E99").status_code == 404
    assert client.get("/api/figures/unknown").status_code == 404

def test_experiment_metadata():
    response = client.get("/api/experiments/E25")
    assert response.status_code == 200
    data = response.json()
    assert data["row_count"] > 0
    assert data["label"].startswith("Archived")

def test_audit_not_falsely_claimed():
    data = client.get("/api/validation").json()
    assert data["latest_test_run"] == "not_executed"
    assert data["evidence"]["E25"]["audit_status"] == "not_run_in_dashboard"
