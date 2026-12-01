"""E06: seeded GA, BPSO, and random placement under matched fitness budgets."""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sensorplacement.baselines import random_search, greedy_placement, exhaustive_optimum  # noqa: E402
from sensorplacement.bpso import BPSOConfig, binary_pso  # noqa: E402
from sensorplacement.ga import GAConfig, genetic_algorithm  # noqa: E402
from sensorplacement.scenario import build_scenario  # noqa: E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402
from sensorplacement.visualization import draw_scenario  # noqa: E402


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def stats(values) -> dict:
    numbers = list(values)
    return {
        "n": len(numbers), "mean": statistics.mean(numbers),
        "sample_sd": statistics.stdev(numbers) if len(numbers) >= 2 else 0.0,
        "median": statistics.median(numbers), "minimum": min(numbers),
        "maximum": max(numbers),
    }


def plot_convergence(ga_runs, bpso_runs, greedy, oracle, output: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    n = len(ga_runs[0].history)
    xs = list(range(1, n + 1))
    fig, ax = plt.subplots(figsize=(9, 5.1))
    for name, runs in (("GA", ga_runs), ("BPSO", bpso_runs)):
        means = [statistics.mean(run.history[i]["best_coverage"] for run in runs)
                 for i in range(n)]
        ax.plot(xs, means, label=f"{name}: mean best-so-far", linewidth=2)
    ax.axhline(greedy.weighted_coverage, ls="--",
               label=f"Greedy ({greedy.evaluations} evaluations)")
    if oracle is not None:
        ax.axhline(oracle.weighted_coverage, ls=":", label="Exact optimum (small graph)")
    ax.set(xlabel="Objective evaluations (initial population included)",
           ylabel="Mean best weighted simulated path coverage",
           title=f"E06: GA vs BPSO — {len(ga_runs)} independent seeded runs")
    ax.set_ylim(0, 1.02)
    ax.grid(alpha=0.25)
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(output, dpi=170)
    plt.close(fig)


def plot_distribution(ga_values, bpso_values, random_values, greedy, oracle, output: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8.7, 5))
    ax.boxplot([ga_values, bpso_values, random_values],
               tick_labels=["GA", "BPSO", "Random search"], showmeans=True)
    ax.axhline(greedy.weighted_coverage, ls="--", label="Greedy")
    if oracle is not None:
        ax.axhline(oracle.weighted_coverage, ls=":", label="Exact optimum")
    ax.set(ylabel="Final weighted simulated path coverage",
           title="E06: final coverage — equal objective-evaluation budgets")
    ax.set_ylim(0, 1.02)
    ax.grid(axis="y", alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output, dpi=170)
    plt.close(fig)


def run(argv=None) -> dict:
    parser = argparse.ArgumentParser(description="E06 GA vs BPSO vs random")
    parser.add_argument("--topology", type=Path, default=ROOT / "data/topologies/Abilene_derived.json")
    parser.add_argument("--entries", default="Seattle,New York")
    parser.add_argument("--targets", default="Atlanta,Houston")
    parser.add_argument("--budget", type=int, default=2, help="Number of deployed sensors")
    parser.add_argument("--max-paths-per-pair", type=int, default=6)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--seed", type=int, default=1805)
    parser.add_argument("--evaluations", type=int, default=400)
    parser.add_argument("--population-size", type=int, default=20)
    parser.add_argument("--swarm-size", type=int, default=20)
    parser.add_argument("--crossover-rate", type=float, default=0.8)
    parser.add_argument("--mutation-rate", type=float, default=None)
    parser.add_argument("--tournament-size", type=int, default=3)
    parser.add_argument("--elite-count", type=int, default=2)
    parser.add_argument("--inertia", type=float, default=0.7)
    parser.add_argument("--cognitive", type=float, default=1.5)
    parser.add_argument("--social", type=float, default=1.5)
    parser.add_argument("--oracle-limit", type=int, default=100_000)
    parser.add_argument("--output-root", type=Path, default=ROOT / "results")
    args = parser.parse_args(argv)
    if args.runs < 2:
        raise ValueError("--runs must be >= 2")
    ga_config = GAConfig(args.population_size, args.evaluations,
                         args.crossover_rate, args.mutation_rate,
                         args.tournament_size, args.elite_count)
    bpso_config = BPSOConfig(swarm_size=args.swarm_size,
                             evaluation_budget=args.evaluations,
                             inertia=args.inertia, cognitive=args.cognitive,
                             social=args.social)
    ga_config.validate()
    bpso_config.validate()

    graph, provenance = load_topology(args.topology)
    scenario = build_scenario(graph, lookup_nodes(graph, args.entries),
                              lookup_nodes(graph, args.targets), args.budget,
                              args.max_paths_per_pair)
    greedy, _ = greedy_placement(scenario)
    combinations = math.comb(len(scenario.eligible), scenario.sensor_budget)
    oracle = (exhaustive_optimum(scenario, max_combinations=args.oracle_limit)
              if combinations <= args.oracle_limit else None)

    output = args.output_root / "E06_ga"
    output.mkdir(parents=True, exist_ok=True)
    run_rows = []
    histories = []
    ga_runs = []
    bpso_runs = []
    random_results = []
    seeds = list(range(args.seed, args.seed + args.runs))

    for seed in seeds:
        started = perf_counter()
        ga = genetic_algorithm(scenario, seed=seed, config=ga_config)
        ga_seconds = perf_counter() - started
        started = perf_counter()
        bpso = binary_pso(scenario, seed=seed, config=bpso_config)
        bpso_seconds = perf_counter() - started
        started = perf_counter()
        random = random_search(scenario, seed=seed, evaluations=args.evaluations)
        random_seconds = perf_counter() - started
        ga_runs.append(ga)
        bpso_runs.append(bpso)
        random_results.append(random)
        for algorithm, value, seconds, sensors in (
            ("GA", ga.result.weighted_coverage, ga_seconds, ga.result.sensors),
            ("BPSO", bpso.result.weighted_coverage, bpso_seconds, bpso.result.sensors),
            ("random_search", random.weighted_coverage, random_seconds, random.sensors),
        ):
            run_rows.append({
                "seed": seed, "algorithm": algorithm, "coverage": value,
                "coverage_percent": 100*value, "sensors": "; ".join(
                    str(graph.nodes[n].get("label", n)) for n in sensors),
                "evaluations": args.evaluations, "runtime_seconds": seconds,
                "optimal_hit": int(abs(value-oracle.weighted_coverage) <= 1e-12)
                if oracle is not None else "",
            })
        for method, experiment in (("GA", ga), ("BPSO", bpso)):
            for event in experiment.history:
                histories.append({
                    "seed": seed, "algorithm": method,
                    "evaluation": event["evaluation"],
                    "generation_or_iteration": event.get("generation", event.get("iteration")),
                    "current_coverage": event["current_coverage"],
                    "best_coverage": event["best_coverage"],
                    "sensor_count": event["current_sensor_count"],
                })

    write_csv(output / "runs.csv", run_rows,
              ["seed", "algorithm", "coverage", "coverage_percent", "sensors",
               "evaluations", "runtime_seconds", "optimal_hit"])
    write_csv(output / "convergence_all_runs.csv", histories,
              ["seed", "algorithm", "evaluation", "generation_or_iteration",
               "current_coverage", "best_coverage", "sensor_count"])
    ga_scores = [r.result.weighted_coverage for r in ga_runs]
    bpso_scores = [r.result.weighted_coverage for r in bpso_runs]
    random_scores = [r.weighted_coverage for r in random_results]
    stats_map = {"GA": stats(ga_scores), "BPSO": stats(bpso_scores),
                 "random_search": stats(random_scores)}
    for key, scores in (("GA", ga_scores), ("BPSO", bpso_scores),
                        ("random_search", random_scores)):
        stats_map[key]["exact_hits"] = (
            sum(abs(v-oracle.weighted_coverage) <= 1e-12 for v in scores)
            if oracle is not None else None)
    manifest = {
        "experiment": "E06 GA versus BPSO and random placement",
        "topology": {
            "path": str(args.topology),
            "sha256": hashlib.sha256(args.topology.read_bytes()).hexdigest(),
            "source_metadata": provenance,
            "nodes": graph.number_of_nodes(), "edges": graph.number_of_edges(),
            "entries": scenario.entries, "targets": scenario.targets,
            "eligible": scenario.eligible, "path_count": len(scenario.paths),
            "sensor_budget": scenario.sensor_budget,
            "path_rule": scenario.path_selection_rule,
            "weight_rule": scenario.weight_rule,
            "feasible_combinations": combinations,
        },
        "evaluation_definition": "one direct scenario.coverage() call; includes initialization and duplicates; elites reuse cached fitness",
        "matched_evaluation_budget": args.evaluations,
        "runs": args.runs, "seeds": seeds,
        "GA_config": asdict(ga_config),
        "GA_effective_mutation_rate": ga_runs[0].effective_mutation_rate,
        "BPSO_config": asdict(bpso_config),
        "results": stats_map,
        "greedy": {"coverage": greedy.weighted_coverage,
                   "evaluations": greedy.evaluations, "sensors": greedy.sensors},
        "exact_optimum": ({"coverage": oracle.weighted_coverage,
                           "evaluations": oracle.evaluations,
                           "sensors": oracle.sensors} if oracle is not None else None),
        "limitations": [
            "The network connectivity is historical; attack origins, protected targets and path weights are simulated.",
            "Weighted path coverage measures observation opportunity, not IDS detection accuracy.",
            "Abilene has very few feasible configurations; 400 evaluations may saturate all search methods.",
            "GA survivor elitism reuses cached fitness; new children consume objective evaluations.",
            "GA repair to exactly k sensors changes its proposal distribution, as does BPSO repair.",
            "Same numerical seed labels do not imply paired random draws across different algorithms.",
            "Greedy uses fewer objective evaluations; its comparison is not equal-budget.",
            "No inferential statistical superiority claim should be made from this one small graph.",
        ],
    }
    (output / "summary.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    plot_convergence(ga_runs, bpso_runs, greedy, oracle, output / "convergence_comparison.png")
    plot_distribution(ga_scores, bpso_scores, random_scores,
                      greedy, oracle, output / "final_coverage_boxplot.png")
    best = max(ga_runs, key=lambda r: r.result.weighted_coverage)
    draw_scenario(graph, scenario, output / "best_ga_placement.png",
                  example_sensors=best.result.sensors)
    print(f"E06 complete: {args.runs} runs; {args.evaluations} evaluations per stochastic algorithm/run")
    print(f"Topology: {graph.number_of_nodes()} nodes; {len(scenario.eligible)} eligible; k={scenario.sensor_budget}; {combinations} combinations")
    for method in ("GA", "BPSO", "random_search"):
        s = stats_map[method]
        print(f"  {method:14}: {s['mean']:.4%} ± {s['sample_sd']:.4%}; exact hits={s['exact_hits']}")
    print(f"  Greedy: {greedy.weighted_coverage:.4%} in {greedy.evaluations} evaluations")
    if oracle:
        print(f"  Exact optimum: {oracle.weighted_coverage:.4%} in {oracle.evaluations} evaluations")
    print(f"Results: {output.resolve()}")
    return manifest


if __name__ == "__main__":
    run()
