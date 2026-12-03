"""Optional integration checks: python api/check_api.py (requires api/requirements.txt)."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from api.main import app

c = TestClient(app)
def test_api():
    assert c.get("/api/health").json()["status"] == "ok"
    topologies = c.get("/api/topologies")
    assert topologies.status_code == 200 and topologies.json()
    topology = c.get("/api/topologies/Abilene_derived")
    assert topology.status_code == 200
    graph = topology.json()
    assert len(graph["nodes"]) == 11 and len(graph["edges"]) == 14
    assert c.get("/api/topologies/../../.env").status_code in (404, 422)
    assert c.get("/api/evidence/e25").status_code == 200
    assert c.get("/api/evidence/not-existing").status_code == 404
    nodes = [n["id"] for n in graph["nodes"]]
    request = {"topology": "Abilene_derived", "algorithm": "ga",
               "entries": [nodes[0]], "targets": [nodes[2]],
               "sensor_budget": 2, "evaluations": 40, "population": 8, "seed": 1805}
    first = c.post("/api/placement/run", json=request)
    second = c.post("/api/placement/run", json=request)
    assert first.status_code == 200, first.text
    assert first.json() == second.json()
    result = first.json()
    assert result["status"] == "new_simulation"
    assert len(result["sensors"]) == 2
    assert 0 <= result["coverage"] <= 1
    assert result["evaluations"] == 40
    bad = dict(request, sensor_budget=9)
    assert c.post("/api/placement/run", json=bad).status_code == 422
    for name in ["bpso", "greedy", "degree", "random", "exact"]:
        response = c.post("/api/placement/run", json=dict(request, algorithm=name))
        assert response.status_code == 200, (name, response.text)
    print("API integration checks PASS: topology, evidence, deterministic GA, all algorithms, validation")

if __name__ == "__main__":
    test_api()
