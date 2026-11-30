"""E05: seeded Binary PSO sensor-placement experiment and fair random control."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
import time
from dataclasses import asdict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sensorplacement.baselines import random_search, greedy_placement, exhaustive_optimum  # noqa: E402
from sensorplacement.bpso import BPSOConfig, binary_pso  # noqa: E402
from sensorplacement.scenario import build_scenario  # noqa: E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402
from sensorplacement.visualization import draw_scenario  # noqa: E402


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def sample_stats(numbers) -> dict:
    values = list(numbers)
    return {
        "n": len(values),
        "mean": statistics.mean(values),
        "sample_sd": statistics.stdev(values) if len(values) > 1 else None,
        "median": statistics.median(values),
        "minimum": min(values),
        "maximum": max(values),
    }


def plot_convergence(runs, random_runs, greedy_value, exact_value, output) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    n_evaluations = len(runs[0].history)
    xs = list(range(1, n_evaluations + 1))
    means = [statistics.mean(r.history[j]["best_coverage"] for r in runs)
             for j in range(n_evaluations)]
    if len(runs) > 1:
        stdevs = [statistics.stdev(r.history[j]["best_coverage"] for r in runs)
                  for j in range(n_evaluations)]
    else:
        stdevs = [0.0] * n_evaluations

    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.plot(xs, means, label="BPSO: mean best-so-far", linewidth=2)
    ax.fill_between(xs,
                    [max(0.0, m-s) for m, s in zip(means, stdevs)],
                    [min(1.0, m+s) for m, s in zip(means, stdevs)],
                    alpha=0.15, label="BPSO: ±1 sample SD")
    ax.axhline(greedy_value, ls="--", label="Greedy (13 evaluations)")
    if exact_value is not None:
        ax.axhline(exact_value, ls=":", label="Exact optimum (small graph)")
    ax.set_xlabel("Objective-function evaluations (initial population included)")
    ax.set_ylabel("Best weighted simulated attack-path coverage")
    ax.set_ylim(0, 1.02)
    ax.set_title(f"E05 Binary PSO convergence — {len(runs)} independent seeded runs")
    ax.grid(alpha=0.25)
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(output, dpi=170)
    plt.close(fig)


def plot_distributions(runs, random_results, greedy_value, exact_value, output) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8.5, 5))
    ax.boxplot(
        [[x.result.weighted_coverage for x in runs],
         [x.weighted_coverage for x in random_results]],
        tick_labels=["BPSO", "Random search\n(same evaluations)"],
        showmeans=True,
    )
    ax.axhline(greedy_value, ls="--", label="Greedy (13 evaluations)")
    if exact_value is not None:
        ax.axhline(exact_value, ls=":", label="Exact optimum")
    ax.set_ylim(0, 1.02)
    ax.set_ylabel("Best weighted simulated attack-path coverage")
    ax.set_title("E05: independent BPSO vs equal-budget random search")
    ax.grid(axis="y", alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output, dpi=170)
    plt.close(fig)


def run(argv=None) -> dict:
    parser = argparse.ArgumentParser(description="E05 BPSO sensor-placement experiment")
    parser.add_argument("--topology", type=Path, default=ROOT / "data/topologies/Abilene_derived.json")
    parser.add_argument("--entries", default="Seattle,New York")
    parser.add_argument("--targets", default="Atlanta,Houston")
    parser.add_argument("--budget", type=int, default=2, help="Number of deployed sensors (not evaluation budget)")
    parser.add_argument("--max-paths-per-pair", type=int, default=6)
    parser.add_argument("--swarm-size", type=int, default=20)
    parser.add_argument("--evaluations", type=int, default=400)
    parser.add_argument("--inertia", type=float, default=0.7)
    parser.add_argument("--cognitive", type=float, default=1.5)
    parser.add_argument("--social", type=float, default=1.5)
    parser.add_argument("--velocity-limit", type=float, default=4.0)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--seed", type=int, default=1805)
    parser.add_argument("--oracle-limit", type=int, default=100_000)
    parser.add_argument("--output-root", type=Path, default=ROOT / "results")
    args = parser.parse_args(argv)
    if args.runs < 2:
        raise ValueError("--runs must be >= 2 for reproducible sample standard deviation")

    config = BPSOConfig(
        swarm_size=args.swarm_size,
        evaluation_budget=args.evaluations,
        inertia=args.inertia,
        cognitive=args.cognitive,
        social=args.social,
        velocity_limit=args.velocity_limit,
    )
    config.validate()
    graph, provenance = load_topology(args.topology)
    scenario = build_scenario(
        graph, lookup_nodes(graph, args.entries), lookup_nodes(graph, args.targets),
        sensor_budget=args.budget, max_paths_per_pair=args.max_paths_per_pair,
    )
    greedy, _ = greedy_placement(scenario)
    combinations = math.comb(len(scenario.eligible), scenario.sensor_budget)
    exact = exhaustive_optimum(scenario, max_combinations=args.oracle_limit) if combinations <= args.oracle_limit else None

    output = args.output_root / "E05_bpso"
    output.mkdir(parents=True, exist_ok=True)
    seeds = [args.seed + index for index in range(args.runs)]
    bpso_runs = []
    random_results = []
    run_rows = []
    histories = []
    for seed in seeds:
        start = time.perf_counter()
        result = binary_pso(scenario, seed=seed, config=config)
        elapsed = time.perf_counter() - start
        random_result = random_search(scenario, seed=seed, evaluations=config.evaluation_budget)
        assert result.result.evaluations == config.evaluation_budget
        bpso_runs.append(result)
        random_results.append(random_result)
        run_rows.append({
            "seed": seed,
            "algorithm": "E05_binary_pso",
            "sensors": "; ".join(str(graph.nodes[n].get("label", n)) for n in result.result.sensors),
            "coverage": result.result.weighted_coverage,
            "coverage_percent": 100 * result.result.weighted_coverage,
            "random_equal_budget_coverage": random_result.weighted_coverage,
            "evaluations": result.result.evaluations,
            "iterations_completed": result.iterations_completed,
            "runtime_seconds": elapsed,
            "exact_gap": (exact.weighted_coverage - result.result.weighted_coverage) if exact else "",
        })
        for record in result.history:
            histories.append({"seed": seed, **record})

    write_csv(output / "runs.csv", run_rows, [
        "seed", "algorithm", "sensors", "coverage", "coverage_percent",
        "random_equal_budget_coverage", "evaluations", "iterations_completed",
        "runtime_seconds", "exact_gap",
    ])
    write_csv(output / "convergence_all_runs.csv", histories,
              ["seed", "evaluation", "iteration", "particle", "current_coverage",
               "best_coverage", "current_sensor_count"])

    bpso_stats = sample_stats(r.result.weighted_coverage for r in bpso_runs)
    rand_stats = sample_stats(r.weighted_coverage for r in random_results)
    greedy_coverage = greedy.weighted_coverage
    exact_coverage = exact.weighted_coverage if exact else None
    manifest = {
        "experiment": "E05 Binary Particle Swarm Optimisation for sensor placement",
        "scenario": {
            "topology_path": str(args.topology),
            "topology_sha256": hashlib.sha256(args.topology.read_bytes()).hexdigest(),
            "provenance": provenance,
            "nodes": graph.number_of_nodes(),
            "links": graph.number_of_edges(),
            "entries": scenario.entries,
            "targets": scenario.targets,
            "eligible": scenario.eligible,
            "paths_count": len(scenario.paths),
            "sensor_budget": scenario.sensor_budget,
            "path_generation_rule": scenario.path_selection_rule,
            "path_weight_rule": scenario.weight_rule,
        },
        "config": asdict(config),
        "seeds": seeds,
        "objective": "maximize simulated weighted path coverage, with exactly k eligible sensors",
        "evaluation_definition": "one direct coverage() invocation (including repeats); initial swarm included",
        "method": "classical velocity update, sigmoid Bernoulli bit sampling, priority-based cardinality repair",
        "greedy": {"coverage": greedy_coverage, "evaluations": greedy.evaluations},
        "exact_optimum": {"coverage": exact_coverage, "evaluations": exact.evaluations if exact else None,
                           "available": exact is not None, "total_combinations": combinations},
        "bpso": bpso_stats,
        "random_search_same_evaluations": rand_stats,
        "bpso_exact_successes": (
            sum(abs(r.result.weighted_coverage - exact_coverage) <= 1e-12 for r in bpso_runs)
            if exact is not None else None
        ),
        "limitations": [
            "Real topology connectivity; simulated entry/target roles, hypothetical attack paths/weights",
            "Coverage is opportunity for observation, NOT empirical attack detection rate",
            "Small graph has few combinations; large evaluation budget can saturate the search space",
            "Greedy baseline uses a different count of objective evaluations (reported explicitly)",
            "BPSO velocity update requires cardinality repair; repair changes proposal distribution",
            "Comparison with GA and larger graphs belongs to later stages",
        ],
    }
    write_json(output / "summary.json", manifest)
    plot_convergence(bpso_runs, random_results, greedy_coverage, exact_coverage,
                     output / "convergence.png")
    plot_distributions(bpso_runs, random_results, greedy_coverage, exact_coverage,
                       output / "distribution.png")
    best = max(bpso_runs, key=lambda r: r.result.weighted_coverage)
    draw_scenario(graph, scenario, output / "best_placement.png", example_sensors=best.result.sensors)

    print(f"E05 BPSO complete: {args.runs} independent runs, {args.evaluations} evaluations/run")
    print(f"Topology: {graph.number_of_nodes()} nodes, {graph.number_of_edges()} links; candidates={len(scenario.eligible)}, sensors={scenario.sensor_budget}")
    print(f"BPSO mean ± sample SD: {bpso_stats['mean']:.4%} ± {bpso_stats['sample_sd']:.4%}")
    print(f"Random {args.evaluations}-draw mean ± sample SD: {rand_stats['mean']:.4%} ± {rand_stats['sample_sd']:.4%}")
    print(f"Greedy: {greedy_coverage:.4%} ({greedy.evaluations} evaluations)")
    if exact is not None:
        print(f"Exact optimum: {exact_coverage:.4%} ({exact.evaluations} evaluations); BPSO successes: {manifest['bpso_exact_successes']}/{args.runs}")
    print(f"Results: {output.resolve()}")
    return manifest


if __name__ == "__main__":
    run()
