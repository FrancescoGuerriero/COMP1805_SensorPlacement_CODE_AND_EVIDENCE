"""Supplementary E05 pilot: compare BPSO and random search at tighter budgets.

This is a *study-aid experiment*, not a pre-selected significance claim.
"""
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

from sensorplacement.bpso import BPSOConfig, binary_pso  # noqa: E402
from sensorplacement.baselines import exhaustive_optimum, random_search, greedy_placement  # noqa: E402
from sensorplacement.scenario import build_scenario  # noqa: E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402


def run(argv=None):
    ap = argparse.ArgumentParser(description="E05 BPSO budget-sensitivity pilot")
    ap.add_argument("--topology", type=Path, default=ROOT / "data/topologies/Abilene_derived.json")
    ap.add_argument("--entries", default="Seattle,New York")
    ap.add_argument("--targets", default="Atlanta,Houston")
    ap.add_argument("--budget", type=int, default=2, help="Number of deployed sensors")
    ap.add_argument("--max-paths-per-pair", type=int, default=6)
    ap.add_argument("--evaluation-budgets", type=int, nargs="+", default=[8, 13, 20, 40, 100, 400])
    ap.add_argument("--swarm-size", type=int, default=8)
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1805)
    ap.add_argument("--output-root", type=Path, default=ROOT / "results")
    args = ap.parse_args(argv)
    if args.runs < 2 or not args.evaluation_budgets:
        raise ValueError("Specify at least two runs and one budget")
    budgets = sorted(set(args.evaluation_budgets))
    if min(budgets) < args.swarm_size:
        raise ValueError("Each evaluation budget must be >= swarm size")

    graph, _ = load_topology(args.topology)
    scenario = build_scenario(graph, lookup_nodes(graph, args.entries),
                              lookup_nodes(graph, args.targets),
                              args.budget, args.max_paths_per_pair)
    n_combos = math.comb(len(scenario.eligible), scenario.sensor_budget)
    oracle = exhaustive_optimum(scenario, max_combinations=100_000) if n_combos <= 100_000 else None
    greedy, _ = greedy_placement(scenario)
    out = args.output_root / "E05_bpso"
    out.mkdir(parents=True, exist_ok=True)

    raw = []
    summary = []
    for budget in budgets:
        b_scores = []
        r_scores = []
        for i in range(args.runs):
            seed = args.seed + i
            bpso = binary_pso(scenario, seed=seed,
                              config=BPSOConfig(swarm_size=args.swarm_size,
                                                evaluation_budget=budget))
            random = random_search(scenario, seed=seed, evaluations=budget)
            b_scores.append(bpso.result.weighted_coverage)
            r_scores.append(random.weighted_coverage)
            raw.append({
                "budget_evaluations": budget,
                "seed": seed,
                "bpso_coverage": bpso.result.weighted_coverage,
                "random_coverage": random.weighted_coverage,
                "bpso_exact_hit": int(abs(bpso.result.weighted_coverage - oracle.weighted_coverage) < 1e-12) if oracle else "",
                "random_exact_hit": int(abs(random.weighted_coverage - oracle.weighted_coverage) < 1e-12) if oracle else "",
            })
        summary.append({
            "budget_evaluations": budget,
            "swarm_size": args.swarm_size,
            "runs": args.runs,
            "bpso_mean": statistics.mean(b_scores),
            "bpso_sample_sd": statistics.stdev(b_scores),
            "random_mean": statistics.mean(r_scores),
            "random_sample_sd": statistics.stdev(r_scores),
            "bpso_optimum_hit_rate": (sum(abs(x - oracle.weighted_coverage) < 1e-12 for x in b_scores) / args.runs) if oracle else "",
            "random_optimum_hit_rate": (sum(abs(x - oracle.weighted_coverage) < 1e-12 for x in r_scores) / args.runs) if oracle else "",
        })

    for name, data, fields in (
        ("budget_sweep_runs.csv", raw, list(raw[0])),
        ("budget_sweep_summary.csv", summary, list(summary[0])),
    ):
        with (out / name).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(data)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8.4, 5.0))
    ax.plot(budgets, [s["bpso_mean"] for s in summary], "o-", label="BPSO: mean best coverage")
    ax.plot(budgets, [s["random_mean"] for s in summary], "s-", label="Random: mean best coverage")
    ax.axhline(greedy.weighted_coverage, ls="--", label=f"Greedy (evaluations={greedy.evaluations})")
    if oracle is not None:
        ax.axhline(oracle.weighted_coverage, ls=":", label="Exact optimum")
    ax.set_xscale("log")
    ax.set_ylim(0.65, 0.72)  # zoomed axis to reveal small low-budget differences
    ax.set_xlabel("Objective evaluations per run (log scale)")
    ax.set_ylabel("Mean best simulated weighted-path coverage")
    ax.set_title(f"E05 budget sensitivity — {args.runs} independent runs per point (zoomed y-axis)")
    ax.grid(alpha=0.25)
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "budget_sweep.png", dpi=170)
    plt.close(fig)

    manifest = {
        "experiment": "E05 budget sensitivity pilot",
        "topology": str(args.topology), "entries": scenario.entries, "targets": scenario.targets,
        "sensor_budget": scenario.sensor_budget, "paths": len(scenario.paths),
        "runs": args.runs, "seed_base": args.seed, "swarm_size": args.swarm_size,
        "evaluation_budgets": budgets,
        "random_reference": "best of the same number of independently sampled feasible placements",
        "exact_optimum": oracle.weighted_coverage if oracle else None,
        "limitations": [
            "Abilene has only a small discrete feasible space; budget saturation is expected",
            "BPSO and random runs share seed integers, not necessarily matched RNG streams",
            "BPSO begins with a swarm of fixed size; under small budgets, initialization dominates",
            "Attacker paths and weights are simulated; not observed attack detection",
        ],
    }
    (out / "budget_sweep_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("E05 budget sweep:")
    for s in summary:
        print(f"  evaluations={s['budget_evaluations']:>3}: BPSO mean={s['bpso_mean']:.4%}, random mean={s['random_mean']:.4%}; BPSO hit={s['bpso_optimum_hit_rate']}")
    return summary


if __name__ == "__main__":
    run()
