"""E02–E04: independent reproducible comparisons on the same E01 scenario."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sensorplacement.baselines import (  # noqa: E402
    degree_placement, exhaustive_optimum, greedy_placement,
    random_placement, random_search,
)
from sensorplacement.scenario import build_scenario  # noqa: E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402
from sensorplacement.visualization import draw_scenario  # noqa: E402


def _write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _summarise(values: list[float]) -> dict:
    return {
        "n": len(values),
        "mean": statistics.mean(values),
        "sample_sd": statistics.stdev(values) if len(values) > 1 else None,
        "median": statistics.median(values),
        "minimum": min(values),
        "maximum": max(values),
    }


def _labels(graph, nodes) -> list[str]:
    return [str(graph.nodes[n].get("label", n)) for n in nodes]


def _save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _plot_comparison(single, search, degree, greedy, exact, output: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9.2, 5.2))
    ax.boxplot(
        [single, search],
        positions=[1, 2],
        widths=0.45,
        showmeans=True,
        patch_artist=False,
    )
    for pos, value, label in [
        (3, degree.weighted_coverage, "Degree"),
        (4, greedy.weighted_coverage, "Greedy"),
        (5, exact.weighted_coverage, "Exact optimum"),
    ]:
        ax.scatter(pos, value, s=75, zorder=4, label=label)
    ax.set_xticks([1, 2, 3, 4, 5],
                  ["Random: one", "Random: same\nevaluations as greedy", "Degree", "Greedy", "Exact"])
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Weighted simulated attack-path coverage (fraction)")
    ax.set_title("Abilene E02–E04: reproducible sensor-placement baselines")
    ax.grid(axis="y", alpha=0.22)
    ax.text(0.5, -0.22, "Topology: Internet Topology Zoo. Attack paths/weights are simulated, NOT observed incidents.",
            ha="center", transform=ax.transAxes, fontsize=8)
    fig.tight_layout()
    fig.savefig(output, dpi=170, bbox_inches="tight")
    plt.close(fig)


def run(argv=None) -> dict:
    ap = argparse.ArgumentParser(description="E02–E04 cybersecurity placement baselines")
    ap.add_argument("--topology", type=Path, default=ROOT / "data/topologies/Abilene_derived.json")
    ap.add_argument("--entries", default="Seattle,New York")
    ap.add_argument("--targets", default="Atlanta,Houston")
    ap.add_argument("--budget", type=int, default=2)
    ap.add_argument("--max-paths-per-pair", type=int, default=6)
    ap.add_argument("--random-runs", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1805)
    ap.add_argument("--output-root", type=Path, default=ROOT / "results")
    ap.add_argument("--oracle-limit", type=int, default=100_000)
    args = ap.parse_args(argv)
    if args.random_runs < 2:
        raise ValueError("--random-runs must be >= 2 for a sample standard deviation")

    graph, provenance = load_topology(args.topology)
    entries, targets = lookup_nodes(graph, args.entries), lookup_nodes(graph, args.targets)
    scenario = build_scenario(graph, entries, targets, args.budget, args.max_paths_per_pair)
    output_root = args.output_root

    degree = degree_placement(graph, scenario)
    greedy, trace = greedy_placement(scenario)
    exact = exhaustive_optimum(scenario, max_combinations=args.oracle_limit)

    seeds = [args.seed + i for i in range(args.random_runs)]
    single_results = [random_placement(scenario, seed) for seed in seeds]
    # The random-search baseline is given EXACTLY the same number of coverage
    # evaluations as greedy. This is separate from the one-draw baseline.
    search_results = [random_search(scenario, seed, greedy.evaluations) for seed in seeds]

    def result_json(result):
        out = asdict(result)
        out["sensors_labels"] = _labels(graph, result.sensors)
        out["weighted_coverage_percent"] = round(result.weighted_coverage * 100, 6)
        return out

    def result_csv(result):
        return {
            "method": result.method,
            "seed": "" if result.seed is None else result.seed,
            "sensors": "; ".join(_labels(graph, result.sensors)),
            "weighted_coverage": result.weighted_coverage,
            "weighted_coverage_percent": result.weighted_coverage * 100,
            "objective_evaluations": result.evaluations,
            "fraction_of_exact_optimum": result.weighted_coverage / exact.weighted_coverage
                if exact.weighted_coverage else 1.0,
        }

    row_fields = ["method", "seed", "sensors", "weighted_coverage", "weighted_coverage_percent",
                  "objective_evaluations", "fraction_of_exact_optimum"]
    e02 = output_root / "E02_random"
    e03 = output_root / "E03_degree"
    e04 = output_root / "E04_greedy"
    comp = output_root / "comparison"
    for folder in (e02, e03, e04, comp):
        folder.mkdir(parents=True, exist_ok=True)

    _write_csv(e02 / "random_single_runs.csv", [result_csv(r) for r in single_results], row_fields)
    _write_csv(e02 / "random_search_equal_budget.csv", [result_csv(r) for r in search_results], row_fields)
    _save_json(e02 / "summary.json", {
        "single_draw": _summarise([r.weighted_coverage for r in single_results]),
        "equal_budget_random_search": _summarise([r.weighted_coverage for r in search_results]),
        "runs": args.random_runs,
        "seeds": seeds,
        "evaluations_per_random_search_run": greedy.evaluations,
        "sampling_with_replacement_between_candidates": True,
    })
    _save_json(e03 / "placement.json", result_json(degree))
    _save_json(e04 / "placement.json", result_json(greedy))
    _write_csv(e04 / "greedy_trace.csv", [
        {**t, "selected_label": graph.nodes[t["selected_node"]].get("label", t["selected_node"])}
        for t in trace],
        ["step", "selected_node", "selected_label", "marginal_gain", "cumulative_coverage", "cumulative_evaluations"],
    )
    _save_json(comp / "exact_optimum_small_graph.json", result_json(exact))

    summary_rows = [
        {"method": "E02_random_single", "runs": len(single_results), "mean_coverage": statistics.mean(r.weighted_coverage for r in single_results),
         "sample_sd": statistics.stdev(r.weighted_coverage for r in single_results), "evaluations_per_run": 1},
        {"method": "E02_random_search_equal_budget", "runs": len(search_results), "mean_coverage": statistics.mean(r.weighted_coverage for r in search_results),
         "sample_sd": statistics.stdev(r.weighted_coverage for r in search_results), "evaluations_per_run": greedy.evaluations},
        {"method": "E03_degree", "runs": 1, "mean_coverage": degree.weighted_coverage,
         "sample_sd": "", "evaluations_per_run": degree.evaluations},
        {"method": "E04_greedy", "runs": 1, "mean_coverage": greedy.weighted_coverage,
         "sample_sd": "", "evaluations_per_run": greedy.evaluations},
        {"method": "small_graph_exact_oracle", "runs": 1, "mean_coverage": exact.weighted_coverage,
         "sample_sd": "", "evaluations_per_run": exact.evaluations},
    ]
    _write_csv(comp / "baseline_comparison.csv", summary_rows,
               ["method", "runs", "mean_coverage", "sample_sd", "evaluations_per_run"])

    _plot_comparison([r.weighted_coverage for r in single_results],
                     [r.weighted_coverage for r in search_results], degree, greedy, exact,
                     comp / "baseline_comparison.png")
    draw_scenario(graph, scenario, comp / "greedy_placement.png", example_sensors=greedy.sensors)

    manifest = {
        "experiment": "E02–E04 baseline comparison; E05/E06 evolutionary algorithms not included",
        "topology_input": str(args.topology.relative_to(ROOT)) if args.topology.is_relative_to(ROOT) else str(args.topology),
        "topology_sha256": hashlib.sha256(args.topology.read_bytes()).hexdigest(),
        "provenance": provenance,
        "graph_nodes": graph.number_of_nodes(),
        "graph_edges": graph.number_of_edges(),
        "sensor_budget": scenario.sensor_budget,
        "eligible_locations": _labels(graph, scenario.eligible),
        "simulated_entry_points": _labels(graph, scenario.entries),
        "simulated_protected_assets": _labels(graph, scenario.targets),
        "simulated_path_count": len(scenario.paths),
        "path_generation_rule": scenario.path_selection_rule,
        "path_weight_rule": scenario.weight_rule,
        "objective": "maximize weighted share of hypothetical paths intersected by ≥1 chosen eligible node",
        "constraints": "exactly k sensors; entry/asset nodes excluded; unit sensor costs",
        "random_seed_base": args.seed,
        "random_repetitions": args.random_runs,
        "random_search_objective_evaluations_per_run": greedy.evaluations,
        "results": {
            "degree": result_json(degree),
            "greedy": result_json(greedy),
            "exact_optimum": result_json(exact),
            "random_single": _summarise([r.weighted_coverage for r in single_results]),
            "random_search_equal_budget": _summarise([r.weighted_coverage for r in search_results]),
        },
        "limitations": [
            "Topology connectivity is real; entry/asset roles, paths and weights are simulated",
            "Coverage means path interception opportunity, not observed IDS detection probability",
            "The exact oracle is valid only for small feasible combination counts",
            "Random and heuristics differ in objective evaluations; equal-budget random search is reported separately",
            "Degree heuristic is topology-only and ignores path weights",
        ],
    }
    _save_json(comp / "experiment_manifest.json", manifest)

    print(f"Topology: {graph.number_of_nodes()} nodes, {graph.number_of_edges()} links")
    print(f"Candidate paths: {len(scenario.paths)} | Eligible nodes: {len(scenario.eligible)} | Budget: {scenario.sensor_budget}")
    print(f"E02 random 1-draw mean: {summary_rows[0]['mean_coverage']:.4%} (n={args.random_runs})")
    print(f"E02 random {greedy.evaluations}-draw search mean: {summary_rows[1]['mean_coverage']:.4%} (n={args.random_runs})")
    print(f"E03 degree: {degree.weighted_coverage:.4%} | {_labels(graph, degree.sensors)}")
    print(f"E04 greedy: {greedy.weighted_coverage:.4%} | {_labels(graph, greedy.sensors)} | evaluations: {greedy.evaluations}")
    print(f"Exact oracle: {exact.weighted_coverage:.4%} | {_labels(graph, exact.sensors)} | evaluations: {exact.evaluations}")
    print(f"Saved results: {output_root.resolve()}")
    return manifest


if __name__ == "__main__":
    run()
