"""E09: unseen-seed replication of E08 choices plus post-hoc one-sensor failure.

No tuning is performed on confirmation seeds. The *same* fixed topologies,
entry/target assumptions and objective as E07/E08 are reused. New seeds test
stochastic repeatability, not generalisation to unseen topology/attack data.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from dataclasses import asdict
from pathlib import Path
from random import Random
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402
from sensorplacement.scenario import build_scenario  # noqa: E402
from sensorplacement.baselines import degree_placement, greedy_placement, exhaustive_optimum, random_search  # noqa: E402
from sensorplacement.bpso import BPSOConfig, binary_pso  # noqa: E402
from sensorplacement.ga import GAConfig, genetic_algorithm  # noqa: E402
from sensorplacement.robustness import failure_profile, exhaustive_robust_optimum  # noqa: E402
from run_e07_larger_topologies import SCENARIOS, summarise  # noqa: E402

E08_FIRST_SEED = 1805
E08_LAST_SEED = 1834
METHOD_ORDER = ("GA_reference", "GA_crossover095", "BPSO_reference", "BPSO_swarm40", "random_search")
FIELDS = ("coverage", "worst_failure_coverage", "mean_failure_coverage", "worst_drop_pp")


def _write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _paired_ci(paired: list[float], seed: int, replicates: int = 2000) -> tuple[float, float]:
    """Deterministic percentile bootstrap of paired per-seed differences."""
    if len(paired) < 2 or replicates < 100:
        raise ValueError("At least two paired runs and 100 bootstrap replicates required")
    rng = Random(seed)
    n = len(paired)
    samples = sorted(sum(paired[rng.randrange(n)] for _ in range(n))/n
                     for _ in range(replicates))
    lo_idx = int(0.025*(replicates-1))
    hi_idx = int(0.975*(replicates-1))
    return samples[lo_idx], samples[hi_idx]


def _paired_comparison(a_rows: list[dict], b_rows: list[dict], field: str, bootstrap_seed: int,
                       bootstrap_reps: int) -> dict:
    a = {r["seed"]: float(r[field]) for r in a_rows}
    b = {r["seed"]: float(r[field]) for r in b_rows}
    if a.keys() != b.keys():
        raise ValueError("Paired seeds differ")
    differences = [100*(a[seed]-b[seed]) for seed in sorted(a)]
    low, high = _paired_ci(differences, bootstrap_seed, bootstrap_reps)
    return {
        "metric": field,
        "runs": len(differences),
        "mean_delta_pp": statistics.mean(differences),
        "sample_sd_delta_pp": statistics.stdev(differences),
        "bootstrap_95_low_pp": low,
        "bootstrap_95_high_pp": high,
        "positive_seed_deltas": sum(x > 1e-12 for x in differences),
        "zero_seed_deltas": sum(abs(x) <= 1e-12 for x in differences),
    }


def _configurations(topology: str, evaluations: int) -> dict[str, object]:
    # Locked before confirmation using E08 means: crossover 0.95 was higher
    # than 0.80 on every network. BPSO default was highest on AARNet/GEANT;
    # on GARR, a 40-particle swarm had the best E08 mean.
    configs: dict[str, object] = {
        "GA_reference": GAConfig(evaluation_budget=evaluations),
        "GA_crossover095": GAConfig(evaluation_budget=evaluations, crossover_rate=0.95),
        "BPSO_reference": BPSOConfig(evaluation_budget=evaluations),
    }
    if topology == "Garr201201":
        configs["BPSO_swarm40"] = BPSOConfig(evaluation_budget=evaluations, swarm_size=40)
    for config in configs.values():
        config.validate()
    return configs


def _plot_means(rows: list[dict], yfield: str, ylabel: str, title: str, output: Path) -> None:
    networks = list(SCENARIOS)
    fig, axes = plt.subplots(1, 3, figsize=(14, 5), sharey=True)
    for ax, name in zip(axes, networks):
        local = [r for r in rows if r["topology"] == name]
        methods = [m for m in METHOD_ORDER if any(r["method"] == m for r in local)]
        yy = [100*statistics.mean([r[yfield] for r in local if r["method"] == m]) for m in methods]
        sds = [100*statistics.stdev([r[yfield] for r in local if r["method"] == m]) for m in methods]
        xs = list(range(len(methods)))
        ax.bar(xs, yy, yerr=sds, capsize=3)
        ax.set_xticks(xs, [m.replace("_", "\n", 1) for m in methods], rotation=30, ha="right", fontsize=8)
        ax.set_title(name)
        ax.set_ylim(0, 105)
        ax.grid(axis="y", alpha=.2)
    axes[0].set_ylabel(ylabel)
    fig.suptitle(title + "\n30 held-out seeds, 100 fitness evaluations; SD error bars")
    fig.text(.01, .01, "Historical real topology; hypothetical attack paths. Failure = remove one selected sensor without replacement.", fontsize=8)
    fig.tight_layout(rect=(0,.05,1,.88))
    fig.savefig(output, dpi=170)
    plt.close(fig)


def _plot_nominal_failure(rows: list[dict], output: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(13,4.5), sharex=True, sharey=True)
    for ax, network in zip(axes, SCENARIOS):
        for method in ("GA_reference", "GA_crossover095", "BPSO_reference", "random_search"):
            subset = [r for r in rows if r["topology"] == network and r["method"] == method]
            ax.scatter([100*r["coverage"] for r in subset],
                       [100*r["worst_failure_coverage"] for r in subset],
                       s=18, alpha=.35, label=method)
        ax.plot([0,100],[0,100],linestyle="--",linewidth=.75,alpha=.3)
        ax.set_title(network)
        ax.set(xlim=(0,102),ylim=(0,102))
        ax.grid(alpha=.18)
    axes[0].set_ylabel("Worst-case coverage after one sensor failure (%)")
    axes[1].set_xlabel("Nominal weighted path coverage (%)")
    axes[-1].legend(loc="lower left", fontsize=7)
    fig.suptitle("E09: nominal coverage vs post-failure robustness")
    fig.tight_layout()
    fig.savefig(output,dpi=175)
    plt.close(fig)


def run(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(description="E09 held-out-seed replication and single-sensor failure robustness")
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--seed", type=int, default=81805)
    parser.add_argument("--evaluations", type=int, default=100)
    parser.add_argument("--topologies", nargs="+", choices=list(SCENARIOS), default=list(SCENARIOS))
    parser.add_argument("--max-paths-per-pair", type=int, default=8)
    parser.add_argument("--oracle-limit", type=int, default=2000)
    parser.add_argument("--bootstrap-replicates", type=int, default=2000)
    parser.add_argument("--output-root", type=Path, default=ROOT/"results"/"E09_seed_robustness")
    args = parser.parse_args(argv)
    if args.runs < 2 or args.evaluations < 40 or args.bootstrap_replicates < 100:
        raise ValueError("Require runs >= 2, evaluations >= 40, bootstrap >= 100")
    if not (args.seed > E08_LAST_SEED or args.seed + args.runs - 1 < E08_FIRST_SEED):
        raise ValueError("E09 confirmation seeds must not overlap the E08 discovery seeds 1805–1834")
    if args.max_paths_per_pair < 1:
        raise ValueError("Path count must be positive")
    out = args.output_root
    out.mkdir(parents=True, exist_ok=True)
    runs: list[dict] = []
    failure_rows: list[dict] = []
    summary: list[dict] = []
    paired_rows: list[dict] = []
    reference_rows: list[dict] = []
    metadata: list[dict] = []

    for name in args.topologies:
        spec = SCENARIOS[name]
        path = ROOT/"data"/"topologies"/f"{name}_derived.json"
        graph, source = load_topology(path)
        scenario = build_scenario(graph, lookup_nodes(graph,spec["entries"]),
                                  lookup_nodes(graph,spec["targets"]),
                                  spec["k"],args.max_paths_per_pair)
        options = math.comb(len(scenario.eligible),scenario.sensor_budget)
        if options > args.oracle_limit:
            raise ValueError("E09 requires exact reference for each chosen topology; increase --oracle-limit")
        exact = exhaustive_optimum(scenario,max_combinations=args.oracle_limit)
        robust_exact = exhaustive_robust_optimum(scenario,max_combinations=args.oracle_limit)
        greedy,_ = greedy_placement(scenario)
        degree = degree_placement(graph,scenario)
        for baseline_name, baseline in [("greedy",greedy),("degree",degree),("exact_nominal",exact)]:
            robust = failure_profile(scenario,baseline.sensors)
            reference_rows.append({
                "topology":name,"method":baseline_name,"coverage":baseline.weighted_coverage,
                "worst_failure_coverage":robust.worst_failure_coverage,
                "mean_failure_coverage":robust.mean_failure_coverage,
                "sensors":";".join(baseline.sensors),"nominal_evaluations":baseline.evaluations,
            })
        reference_rows.append({
            "topology":name,"method":"exact_robustness","coverage":robust_exact.nominal_coverage,
            "worst_failure_coverage":robust_exact.worst_failure_coverage,
            "mean_failure_coverage":failure_profile(scenario,robust_exact.sensors).mean_failure_coverage,
            "sensors":";".join(robust_exact.sensors),
            "nominal_evaluations":"not part of stochastic comparison",
        })
        configs=_configurations(name,args.evaluations)
        for seed in range(args.seed,args.seed+args.runs):
            for method in [*configs,"random_search"]:
                t=perf_counter()
                if method.startswith("GA"):
                    result=genetic_algorithm(scenario,seed=seed,config=configs[method]).result
                elif method.startswith("BPSO"):
                    result=binary_pso(scenario,seed=seed,config=configs[method]).result
                else:
                    result=random_search(scenario,seed=seed,evaluations=args.evaluations)
                runtime=perf_counter()-t
                assert result.evaluations == args.evaluations
                profile=failure_profile(scenario,result.sensors)
                assert len(result.sensors)==scenario.sensor_budget
                row={
                    "topology":name,"seed":seed,"method":method,"evaluations":result.evaluations,
                    "coverage":result.weighted_coverage,"worst_failure_coverage":profile.worst_failure_coverage,
                    "mean_failure_coverage":profile.mean_failure_coverage,
                    "worst_drop_pp":100*profile.worst_absolute_drop,
                    "mean_drop_pp":100*profile.mean_absolute_drop,
                    "worst_failed_sensor":profile.worst_failed_sensor,
                    "exact_nominal_hit":int(abs(result.weighted_coverage-exact.weighted_coverage)<1e-12),
                    "exact_robust_hit":int(abs(profile.worst_failure_coverage-robust_exact.worst_failure_coverage)<1e-12),
                    "runtime_seconds":runtime,"sensors":";".join(result.sensors),
                }
                runs.append(row)
                for failed, remaining_cov in profile.after_failure:
                    failure_rows.append({
                        "topology":name,"seed":seed,"method":method,
                        "deployed_sensors":";".join(result.sensors),"failed_sensor":failed,
                        "coverage_after_failure":remaining_cov,
                        "coverage_loss_pp":100*(profile.nominal_coverage-remaining_cov),
                    })
        local=[r for r in runs if r["topology"]==name]
        for method in [*configs,"random_search"]:
            selection=[r for r in local if r["method"]==method]
            stats={field:summarise([r[field] for r in selection]) for field in FIELDS}
            summary.append({
                "topology":name,"method":method,"runs":args.runs,
                "evaluation_budget":args.evaluations,
                "mean_coverage":stats["coverage"]["mean"],
                "sd_coverage":stats["coverage"]["sample_sd"],
                "mean_worst_failure":stats["worst_failure_coverage"]["mean"],
                "sd_worst_failure":stats["worst_failure_coverage"]["sample_sd"],
                "mean_expected_failure":stats["mean_failure_coverage"]["mean"],
                "mean_worst_drop_pp":stats["worst_drop_pp"]["mean"],
                "sd_worst_drop_pp":stats["worst_drop_pp"]["sample_sd"],
                "nominal_exact_hits":sum(r["exact_nominal_hit"] for r in selection),
                "robust_exact_hits":sum(r["exact_robust_hit"] for r in selection),
                "mean_runtime_s":statistics.mean(r["runtime_seconds"] for r in selection),
                "nominal_exact_optimum":exact.weighted_coverage,
                "robust_exact_optimum":robust_exact.worst_failure_coverage,
            })
        pair_names=[("GA_crossover095","GA_reference"),
                    ("GA_crossover095","random_search"),
                    ("BPSO_reference","random_search")]
        if "BPSO_swarm40" in configs:
            pair_names.append(("BPSO_swarm40","BPSO_reference"))
        for idx,(a,b) in enumerate(pair_names):
            ar=[r for r in local if r["method"]==a]
            br=[r for r in local if r["method"]==b]
            for mi,metric in enumerate(["coverage","worst_failure_coverage"]):
                record=_paired_comparison(ar,br,metric,
                                          bootstrap_seed=9000+idx*13+mi+list(SCENARIOS).index(name)*101,
                                          bootstrap_reps=args.bootstrap_replicates)
                paired_rows.append({"topology":name,"comparison":f"{a} minus {b}",**record})
        metadata.append({
            "topology":name,"nodes":graph.number_of_nodes(),"links":graph.number_of_edges(),
            "eligible":len(scenario.eligible),"budget_k":scenario.sensor_budget,"attack_paths":len(scenario.paths),
            "placement_count":options,"dataset_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "source":source,"entries":scenario.entries,"targets":scenario.targets,
            "original_objective_exact":asdict(exact),
            "robust_objective_exact":asdict(robust_exact),
            "greedy":asdict(greedy),
            "optimiser_settings":{m:asdict(c) for m,c in configs.items()},
        })
        print(f"{name}: {len(scenario.eligible)} eligible; {options} feasible placements; exact coverage "
              f"{exact.weighted_coverage:.5f}; robust optimum {robust_exact.worst_failure_coverage:.5f}")
        for row in summary:
            if row["topology"] == name:
                print(f"  {row['method']:<18} nominal={100*row['mean_coverage']:.2f}% "
                      f"worst-failure={100*row['mean_worst_failure']:.2f}% "
                      f"nominal-optimal {row['nominal_exact_hits']}/{args.runs}")

    _write_csv(out/"runs.csv",runs,["topology","seed","method","evaluations","coverage",
               "worst_failure_coverage","mean_failure_coverage","worst_drop_pp","mean_drop_pp",
               "worst_failed_sensor","exact_nominal_hit","exact_robust_hit","runtime_seconds","sensors"])
    _write_csv(out/"failure_events.csv",failure_rows,["topology","seed","method","deployed_sensors",
               "failed_sensor","coverage_after_failure","coverage_loss_pp"])
    _write_csv(out/"summary.csv",summary,list(summary[0]))
    _write_csv(out/"paired_bootstrap.csv",paired_rows,list(paired_rows[0]))
    _write_csv(out/"deterministic_references.csv",reference_rows,list(reference_rows[0]))
    if set(args.topologies)==set(SCENARIOS):
        _plot_means(runs,"coverage","Mean weighted path coverage (%)",
                    "E09 independent-seed confirmation",out/"nominal_coverage.png")
        _plot_means(runs,"worst_failure_coverage","Mean worst-case coverage (%)",
                    "E09 one-sensor failure robustness",out/"worst_failure_coverage.png")
        _plot_nominal_failure(runs,out/"coverage_robustness_tradeoff.png")
    manifest={
        "experiment":"E09: fixed E08 choices, unseen-seed replication, post-hoc one-sensor removal",
        "parameters":vars(args)|{"output_root":str(out)},
        "confirmation_seeds":list(range(args.seed,args.seed+args.runs)),
        "discovery_seed_range":[E08_FIRST_SEED,E08_LAST_SEED],
        "config_selection":"GA crossover 0.95 on all networks; BPSO baseline on Aarnet/Geant; BPSO 40-particle population on GARR. Selected from E08 and frozen before E09 holdout seed runs.",
        "fitness_calls_stochastic":sum(r["evaluations"] for r in runs),
        "number_unique_stochastic_runs":len(runs),
        "posthoc_failure_evaluation_calls":len(runs)* (1 + metadata[0]["budget_k"]) if len(set(x["budget_k"] for x in metadata))==1 else sum((1+next(m["budget_k"] for m in metadata if m["topology"]==r["topology"])) for r in runs),
        "failure_explanation":"Per returned placement: normal coverage and k one-failed-sensor coverages (post-hoc, not counted toward optimiser fitness budget).",
        "exact_oracle_coverage_calls":sum(x["original_objective_exact"]["evaluations"] for x in metadata),
        "robust_oracle_coverage_calls":sum(x["robust_objective_exact"]["coverage_calls"] for x in metadata),
        "scenarios":metadata,
        "limitations":[
            "Holdout seeds are independent random seeds, not unseen graph instances or true cyber intrusion observations.",
            "Historical real topology connectivity; simulated attack paths, target/entry roles and weights.",
            "Attackers are not modelled as adapting routes after sensor failure.",
            "One sensor always fails; no replacement or reconfiguration; failure locations treated equally for the mean and adversarially for the worst.",
            "Robust optimum is a distinct objective, not the E07/E08 nominal-coverage objective; not same-budget algorithm competition.",
            "Bootstrap intervals are exploratory, uncorrected for multiple comparisons and derived from paired random seeds.",
        ],
    }
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2,default=str),encoding="utf-8")
    return {"summary":summary,"paired":paired_rows,"runs":runs,"manifest":manifest}


if __name__=="__main__":
    run()
