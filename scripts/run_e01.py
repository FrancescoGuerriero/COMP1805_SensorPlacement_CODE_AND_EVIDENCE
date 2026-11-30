"""E01 research preparation: validate topology, construct a hypothetical scenario, plot it."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sensorplacement.topology import load_topology, lookup_nodes
from sensorplacement.scenario import build_scenario, coverage
from sensorplacement.visualization import draw_scenario


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topology", type=Path, default=ROOT / "data/topologies/Abilene_derived.json")
    ap.add_argument("--entries", default="Seattle,New York")
    ap.add_argument("--targets", default="Atlanta,Houston")
    ap.add_argument("--budget", type=int, default=2)
    ap.add_argument("--max-paths-per-pair", type=int, default=6)
    ap.add_argument("--example-sensors", default="Denver,Kansas City")
    ap.add_argument("--output", type=Path, default=ROOT / "results/E01")
    args = ap.parse_args()

    graph, source = load_topology(args.topology)
    entries = lookup_nodes(graph, args.entries)
    targets = lookup_nodes(graph, args.targets)
    scenario = build_scenario(graph, entries, targets, args.budget, args.max_paths_per_pair)
    examples = lookup_nodes(graph, args.example_sensors) if args.example_sensors else ()
    example_cov = coverage(scenario, examples)
    args.output.mkdir(parents=True, exist_ok=True)

    with (args.output / "paths.csv").open("w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["path_id", "entry", "target", "nodes", "hops", "hypothetical_weight"])
        for i,p in enumerate(scenario.paths,1):
            names = [str(graph.nodes[n].get("label",n)) for n in p.nodes]
            wr.writerow([i, graph.nodes[p.entry].get("label",p.entry),
                         graph.nodes[p.target].get("label",p.target), " -> ".join(names), len(p.nodes)-1, f"{p.weight:.12f}"])

    summary = {
        "experiment": "E01 / scenario construction only — NOT an optimisation result",
        "dataset": "Internet Topology Zoo / Abilene historical backbone connectivity",
        "provenance": source,
        "input_file": args.topology.name,
        "input_sha256": hashlib.sha256(args.topology.read_bytes()).hexdigest(),
        "graph_nodes": graph.number_of_nodes(),
        "graph_edges": graph.number_of_edges(),
        "entries": [graph.nodes[n].get("label",n) for n in entries],
        "protected_assets": [graph.nodes[n].get("label",n) for n in targets],
        "eligible_sensor_locations": [graph.nodes[n].get("label",n) for n in scenario.eligible],
        "sensor_budget": scenario.sensor_budget,
        "candidate_path_count": len(scenario.paths),
        "path_weight_sum": sum(p.weight for p in scenario.paths),
        "path_generation": scenario.path_selection_rule,
        "path_weights": scenario.weight_rule,
        "example_sensors": [graph.nodes[n].get("label",n) for n in examples],
        "example_coverage_fraction": example_cov,
        "coverage_interpretation": "Fraction of hypothetical weighted paths containing >=1 chosen eligible node. Not measured IDS detection.",
        "assumptions": [
            "Observed topology links are undirected and treated as possible two-way transitions",
            "Entry points and protected assets are simulated and cannot be instrumented",
            "Path choice is hypothetical shortest-simple-path enumeration, not actual attacker movement",
            "Each eligible node has unit installation cost; no sensor failures in E01",
            "Path weights are researcher-defined and not empirical attack probabilities"
        ]
    }
    (args.output / "scenario.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    draw_scenario(graph, scenario, args.output / "topology.png", example_sensors=examples)
    print(json.dumps({k: summary[k] for k in ("graph_nodes", "graph_edges", "candidate_path_count", "sensor_budget", "example_coverage_fraction")}, indent=2))
    print("Saved:", args.output)


if __name__ == "__main__":
    run()
