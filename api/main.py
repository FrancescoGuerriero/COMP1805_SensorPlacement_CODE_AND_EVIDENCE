"""Read-only research evidence API. Never executes experiments or serves private CIC-IDS2017 data."""
from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

ROOT = Path(__file__).resolve().parents[1]
TOPOLOGIES = ROOT / "data" / "topologies"
RESULTS = ROOT / "results"
DATASETS = {
    "E07": ("E07_larger_topologies", "summary.csv"),
    "E19": ("E19_multiobjective", "summary.csv"),
    "E23": ("E23_minimax_probability", "summary.csv"),
    "E24": ("E24_distributionally_robust", "summary.csv"),
    "E25": ("E25_out_of_distribution", "summary.csv"),
}
FIGURES = {
    "e19": "results/E19_multiobjective/pareto_hypervolume.png",
    "e24": "results/E24_distributionally_robust/distributional_sensitivity.png",
    "e25": "results/E25_out_of_distribution/ood_generalisation.png",
}
NAME = re.compile(r"^[A-Za-z0-9_\-]+$")
app = FastAPI(title="COMP1805 Sensor Placement Evidence API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

def read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Archived evidence not found")
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))

@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "archived-evidence", "experiment_scope": "E01-E25"}

@app.get("/api/topologies")
def topologies():
    return [
        {"id": p.stem, "name": p.stem.removesuffix("_derived").replace("_", " ")}
        for p in sorted(TOPOLOGIES.glob("*_derived.json"))
        if p.is_file()
    ]

@app.get("/api/topologies/{topology_id}")
def topology(topology_id: str):
    if not NAME.fullmatch(topology_id):
        raise HTTPException(status_code=400, detail="Invalid topology identifier")
    path = TOPOLOGIES / f"{topology_id}.json"
    if not path.is_file() or not path.name.endswith("_derived.json"):
        raise HTTPException(status_code=404, detail="Topology not found")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise HTTPException(status_code=500, detail="Invalid archived topology") from exc

@app.get("/api/experiments")
def experiments():
    return [
        {"id": stage, "available": (RESULTS / folder / name).is_file()}
        for stage, (folder, name) in DATASETS.items()
    ]

@app.get("/api/experiments/{stage}")
def experiment(stage: str):
    if stage not in DATASETS:
        raise HTTPException(status_code=404, detail="Unknown experiment")
    folder, filename = DATASETS[stage]
    rows = read_csv(RESULTS / folder / filename)
    return {"stage": stage, "source": f"results/{folder}/{filename}",
            "rows": rows, "row_count": len(rows),
            "label": "Archived results — no experiment executed"}

@app.get("/api/figures")
def figures():
    return [{"id": k, "url": f"/api/figures/{k}", "source": v} for k, v in FIGURES.items()
            if (ROOT / v).is_file()]

@app.get("/api/figures/{figure_id}")
def figure(figure_id: str):
    path = FIGURES.get(figure_id)
    if path is None or not (ROOT / path).is_file():
        raise HTTPException(status_code=404, detail="Figure not found")
    return FileResponse(ROOT / path, media_type="image/png")

@app.get("/api/validation")
def validation():
    statuses = {}
    for stage in ("E23", "E24", "E25"):
        directory = {"E23": "E23_minimax_probability",
                     "E24": "E24_distributionally_robust",
                     "E25": "E25_out_of_distribution"}[stage]
        manifest = RESULTS / directory / "manifest.json"
        statuses[stage] = {"manifest_present": manifest.is_file(),
                           "audit_status": "not_run_in_dashboard"}
    return {"mode": "metadata_only", "latest_test_run": "not_executed",
            "evidence": statuses,
            "note": "This dashboard does not execute tests or evidence audits."}
