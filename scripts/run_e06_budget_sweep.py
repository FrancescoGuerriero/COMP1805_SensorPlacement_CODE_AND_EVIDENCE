"""E06 low-budget comparison: GA, BPSO, and random search on same scenario."""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sensorplacement.baselines import random_search, greedy_placement, exhaustive_optimum  # noqa: E402
from sensorplacement.bpso import BPSOConfig, binary_pso  # noqa: E402
from sensorplacement.ga import GAConfig, genetic_algorithm  # noqa: E402
from sensorplacement.scenario import build_scenario  # noqa: E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402


def run(argv=None):
    ap = argparse.ArgumentParser(description="E06 tight-budget comparative experiment")
    ap.add_argument("--topology", type=Path, default=ROOT / "data/topologies/Abilene_derived.json")
    ap.add_argument("--entries", default="Seattle,New York")
    ap.add_argument("--targets", default="Atlanta,Houston")
    ap.add_argument("--budget", type=int, default=2)
    ap.add_argument("--max-paths-per-pair", type=int, default=6)
    ap.add_argument("--evaluation-budgets", type=int, nargs="+", default=[8, 13, 20, 40, 100, 400])
    ap.add_argument("--population-size", type=int, default=8)
    ap.add_argument("--swarm-size", type=int, default=8)
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1805)
    ap.add_argument("--crossover-rate", type=float, default=0.8)
    ap.add_argument("--mutation-rate", type=float, default=None)
    ap.add_argument("--elite-count", type=int, default=2)
    ap.add_argument("--output-root", type=Path, default=ROOT / "results")
    args = ap.parse_args(argv)
    if args.runs < 2:
        raise ValueError("--runs must be >= 2")
    budgets = sorted(set(args.evaluation_budgets))
    if not budgets or min(budgets) < max(args.population_size, args.swarm_size):
        raise ValueError("Every budget must be >= both initial population sizes")
    graph, _ = load_topology(args.topology)
    scenario = build_scenario(graph, lookup_nodes(graph, args.entries),
                              lookup_nodes(graph, args.targets), args.budget,
                              args.max_paths_per_pair)
    combinations = math.comb(len(scenario.eligible), scenario.sensor_budget)
    oracle = exhaustive_optimum(scenario) if combinations <= 100_000 else None
    greedy, _ = greedy_placement(scenario)
    output = args.output_root / "E06_ga"
    output.mkdir(parents=True, exist_ok=True)

    raw = []
    summary = []
    for budget in budgets:
        scores = {"GA": [], "BPSO": [], "random_search": []}
        ga_config = GAConfig(population_size=args.population_size,
                             evaluation_budget=budget,
                             crossover_rate=args.crossover_rate,
                             mutation_rate=args.mutation_rate,
                             elite_count=args.elite_count)
        bpso_config = BPSOConfig(swarm_size=args.swarm_size,
                                 evaluation_budget=budget)
        for i in range(args.runs):
            seed = args.seed + i
            results = {
                "GA": genetic_algorithm(scenario, seed=seed, config=ga_config).result.weighted_coverage,
                "BPSO": binary_pso(scenario, seed=seed, config=bpso_config).result.weighted_coverage,
                "random_search": random_search(scenario, seed=seed, evaluations=budget).weighted_coverage,
            }
            raw.append({"evaluations": budget, "seed": seed, **results})
            for algorithm, value in results.items():
                scores[algorithm].append(value)
        row = {"evaluations": budget}
        for algorithm, values in scores.items():
            row[f"{algorithm}_mean"] = statistics.mean(values)
            row[f"{algorithm}_sd"] = statistics.stdev(values)
            row[f"{algorithm}_hit_rate"] = (
                sum(abs(v-oracle.weighted_coverage) <= 1e-12 for v in values) / len(values)
                if oracle is not None else "")
        summary.append(row)

    with (output / "budget_sweep_runs.csv").open("w", newline="", encoding="utf-8") as stream:
        w = csv.DictWriter(stream, fieldnames=["evaluations", "seed", "GA", "BPSO", "random_search"])
        w.writeheader(); w.writerows(raw)
    with (output / "budget_sweep_summary.csv").open("w", newline="", encoding="utf-8") as stream:
        w = csv.DictWriter(stream, fieldnames=list(summary[0]))
        w.writeheader(); w.writerows(summary)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8.6, 5))
    for algorithm in ("GA", "BPSO", "random_search"):
        ax.plot(budgets, [r[f"{algorithm}_mean"] for r in summary], "o-", label=algorithm)
    ax.axhline(greedy.weighted_coverage, ls="--", label=f"Greedy ({greedy.evaluations} evaluations)")
    if oracle is not None:
        ax.axhline(oracle.weighted_coverage, ls=":", label="Exact optimum")
    ax.set_xscale("log")
    ax.set(xlabel="Objective evaluations per run (log scale)",
           ylabel="Mean best simulated weighted-path coverage",
           title=f"E06 budget sensitivity — {args.runs} independent runs")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output / "budget_sweep.png", dpi=170)
    plt.close(fig)

    manifest = {
        "study": "E06 budget sensitivity on fixed scenario",
        "topology": str(args.topology),
        "entries": scenario.entries, "targets": scenario.targets,
        "sensor_budget": args.budget,
        "feasible_configurations": combinations,
        "evaluation_budgets": budgets,
        "population_size": args.population_size,
        "swarm_size": args.swarm_size,
        "runs_per_budget": args.runs,
        "seed_list": [args.seed+i for i in range(args.runs)],
        "ga_crossover_rate": args.crossover_rate,
        "ga_mutation_rate": args.mutation_rate if args.mutation_rate is not None else 1/len(scenario.eligible),
        "ga_elite_count": args.elite_count,
        "greedy_coverage": greedy.weighted_coverage,
        "exact_optimum_coverage": oracle.weighted_coverage if oracle else None,
        "notes": [
            "Data provide real topology links, but attack paths and weights are simulated.",
            "Small Abilene feasible search space saturates at high evaluation budgets.",
            "Stochastic methods have equal objective-evaluation budgets and identical scenarios.",
            "The deterministic greedy baseline uses a different, explicitly reported evaluation count.",
        ],
    }
    (output / "budget_sweep_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("E06 budget sweep (mean best coverage):")
    for row in summary:
        print(f"  {row['evaluations']:>3} evals: GA {row['GA_mean']:.4%}, BPSO {row['BPSO_mean']:.4%}, random {row['random_search_mean']:.4%}")
    return summary


if __name__ == "__main__":
    run()
