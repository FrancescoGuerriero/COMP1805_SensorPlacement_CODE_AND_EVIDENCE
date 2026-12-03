"""Read-only evidence API and bounded interactive placement runs for COMP1805.

Run from the repository root: python -m uvicorn api.main:app --reload
Existing experiment sources and saved results are never modified.
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from sensorplacement.topology import load_topology
from sensorplacement.scenario import build_scenario, coverage
from sensorplacement.baselines import degree_placement, greedy_placement, random_search, exhaustive_optimum
from sensorplacement.ga import GAConfig, genetic_algorithm
from sensorplacement.bpso import BPSOConfig, binary_pso

app = FastAPI(title="COMP1805 SensorPlacement Research API", version="1.0.0",
    description="Saved research evidence and bounded interactive simulations. Not operational IDS.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


class PlacementRequest(BaseModel):
    topology: str = Field(min_length=1, max_length=80)
    algorithm: Literal["ga", "bpso", "greedy", "degree", "random", "exact"] = "ga"
    entries: list[str] = Field(min_length=1, max_length=4)
    targets: list[str] = Field(min_length=1, max_length=4)
    sensor_budget: int = Field(default=2, ge=1, le=8)
    evaluations: int = Field(default=100, ge=20, le=1200)
    population: int = Field(default=12, ge=4, le=40)
    seed: int = Field(default=1805, ge=0, le=2_147_483_647)
    max_paths_per_pair: int = Field(default=6, ge=1, le=12)

    @model_validator(mode="after")
    def check_limits(self):
        if set(self.entries) & set(self.targets):
            raise ValueError("Entry and target nodes must be distinct.")
        if len(set(self.entries)) != len(self.entries) or len(set(self.targets)) != len(self.targets):
            raise ValueError("Entry/target node IDs must not be duplicated.")
        if self.population > self.evaluations:
            raise ValueError("Population must not exceed evaluation budget.")
        return self


def _topology_path(name: str) -> Path:
    names = {p.stem: p for p in (ROOT / "data" / "topologies").glob("*.json")}
    if name not in names:
        raise HTTPException(404, "Unknown topology")
    return names[name]


def _read_csv(rel: str, cap: int = 500) -> list[dict]:
    path = ROOT / rel
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return [row for i, row in enumerate(csv.DictReader(fh)) if i < cap]


def _read_json(rel: str) -> dict:
    path = ROOT / rel
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _node_list(graph):
    out = []
    for node_id, attrs in graph.nodes(data=True):
        out.append({"id": str(node_id), "label": str(attrs.get("label", node_id)),
                    "lat": attrs.get("lat"), "lon": attrs.get("lon"),
                    "degree": graph.degree[node_id]})
    return out


@app.get("/api/health")
def health():
    return {"status": "ok", "project": "COMP1805", "mode": "local research"}


@app.get("/api/overview")
def overview():
    topologies = list((ROOT / "data" / "topologies").glob("*.json"))
    results = [p for p in (ROOT / "results").iterdir() if p.is_dir()] if (ROOT / "results").exists() else []
    return {
        "topology_count": len(topologies), "result_directories": len(results),
        "saved_e25": _read_json("results/E25_out_of_distribution/manifest.json"),
        "limitations": [
            "Topology connectivity is historically sourced; attack routes are simulated.",
            "Simulated path coverage does not measure IDS detection recall.",
            "Local TCP overlay observations do not establish provider-network deployment.",
            "Failure probabilities and disruption events are hypothetical unless separately documented."
        ],
        "evidence_scope": "E01–E25 archived evidence. E26–E28 tooling added; independent empirical results pending."
    }


@app.get("/api/topologies")
def topologies():
    out = []
    for path in sorted((ROOT / "data" / "topologies").glob("*.json")):
        try:
            graph, metadata = load_topology(path)
            out.append({"id": path.stem, "name": metadata.get("name", path.stem),
                        "nodes": graph.number_of_nodes(), "edges": graph.number_of_edges(),
                        "source": metadata.get("source", "Historical topology")})
        except (ValueError, KeyError, json.JSONDecodeError):
            continue
    return out


@app.get("/api/topologies/{name}")
def topology(name: str):
    graph, metadata = load_topology(_topology_path(name))
    return {"id": name, "metadata": metadata, "nodes": _node_list(graph),
            "edges": [{"source": u, "target": v} for u, v in graph.edges()]}


DATASETS = {
    "e19": "results/E19_multiobjective/summary.csv",
    "e23": "results/E23_minimax_probability/summary.csv",
    "e24": "results/E24_distributionally_robust/summary.csv",
    "e25": "results/E25_out_of_distribution/summary.csv",
    "ids": "results/E16_supervised_ids/day_metrics.csv",
}


@app.get("/api/evidence")
def evidence():
    return [{"id": k, "path": v, "rows": len(_read_csv(v, 5000))}
            for k, v in DATASETS.items()]


@app.get("/api/evidence/{name}")
def evidence_table(name: str, limit: int = Query(300, ge=1, le=1000)):
    if name not in DATASETS:
        raise HTTPException(404, "Unknown evidence table")
    return {"name": name, "source": DATASETS[name], "rows": _read_csv(DATASETS[name], cap=limit),
            "status": "archived", "notice": "Historical saved evidence; no experiment was executed by this request."}


@app.get("/api/figures/{stage}/{filename}")
def figure(stage: str, filename: str):
    if not stage.startswith("E") or not stage.replace("_", "").isalnum():
        raise HTTPException(404, "Unknown figure stage")
    if not filename.endswith(".png") or Path(filename).name != filename:
        raise HTTPException(404, "Unknown figure")
    path = (ROOT / "results" / stage / filename).resolve()
    if path.parent != (ROOT / "results" / stage).resolve() or not path.is_file():
        raise HTTPException(404, "Figure not found")
    return FileResponse(path, media_type="image/png")


@app.post("/api/placement/run")
def run_placement(request: PlacementRequest):
    graph, meta = load_topology(_topology_path(request.topology))
    if graph.number_of_nodes() > 100:
        raise HTTPException(422, "Interactive placement limited to at most 100 nodes")
    all_nodes = set(graph.nodes)
    if not set(request.entries + request.targets).issubset(all_nodes):
        raise HTTPException(422, "Entry/target nodes not found in topology")
    try:
        scenario = build_scenario(graph, request.entries, request.targets, request.sensor_budget,
                                  max_paths_per_pair=request.max_paths_per_pair)
        if request.algorithm == "ga":
            run = genetic_algorithm(scenario, seed=request.seed,
                  config=GAConfig(population_size=request.population, evaluation_budget=request.evaluations))
            result, history = run.result, list(run.history)
        elif request.algorithm == "bpso":
            run = binary_pso(scenario, seed=request.seed,
                  config=BPSOConfig(swarm_size=request.population, evaluation_budget=request.evaluations))
            result, history = run.result, list(run.history)
        elif request.algorithm == "greedy":
            result, history = greedy_placement(scenario)
        elif request.algorithm == "degree":
            result, history = degree_placement(graph, scenario), []
        elif request.algorithm == "random":
            result = random_search(scenario, request.seed, request.evaluations)
            history = []
        else:
            if math.comb(len(scenario.eligible), scenario.sensor_budget) > 5000:
                raise HTTPException(422, "Exact search exceeds interactive limit of 5,000 placements")
            result = exhaustive_optimum(scenario, max_combinations=5000)
            history = []
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    observed = [p for p in scenario.paths if set(result.sensors).intersection(p.nodes)]
    return {
        "status": "new_simulation", "method": result.method,
        "topology": request.topology, "sensors": list(result.sensors),
        "coverage": result.weighted_coverage, "evaluations": result.evaluations,
        "seed": result.seed, "history": history,
        "scenario": {"entries": list(scenario.entries), "targets": list(scenario.targets),
                     "eligible_count": len(scenario.eligible), "paths": len(scenario.paths),
                     "covered_paths": len(observed), "weight_rule": scenario.weight_rule},
        "notice": "Hypothetical routes on a historical graph; this is not IDS detection accuracy."
    }
