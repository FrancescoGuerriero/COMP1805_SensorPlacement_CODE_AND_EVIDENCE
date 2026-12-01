from pathlib import Path
from random import Random
import csv
import json
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sensorplacement.ga import GAConfig, _repair_to_k, genetic_algorithm  # noqa: E402
from sensorplacement.bpso import BPSOConfig, binary_pso  # noqa: E402
from sensorplacement.baselines import exhaustive_optimum, random_search  # noqa: E402
from sensorplacement.scenario import build_scenario, coverage  # noqa: E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402


@pytest.fixture
def scenario():
    graph, _ = load_topology(ROOT / "data/topologies/Abilene_derived.json")
    return build_scenario(graph, lookup_nodes(graph, "Seattle,New York"),
                          lookup_nodes(graph, "Atlanta,Houston"), 2, 6)


@pytest.mark.parametrize("bits,k", [
    ([1, 1, 1, 0, 0], 2),
    ([0, 0, 0, 0, 1], 2),
    ([0, 1, 0, 1, 0], 2),
    ([0, 0, 0], 3),
])
def test_repair_keeps_exactly_k(bits, k):
    out = _repair_to_k(bits, k, Random(42))
    assert sum(out) == k
    assert set(out) <= {0, 1}


def test_repair_rejects_invalid():
    for bits, k in [([0, 2], 1), ([1, 1], 0), ([0, 1], 3)]:
        with pytest.raises(ValueError):
            _repair_to_k(bits, k, Random(0))


def test_full_evaluation_count_and_monotonic_history(scenario):
    config = GAConfig(population_size=8, evaluation_budget=35, elite_count=2)
    run = genetic_algorithm(scenario, seed=1805, config=config)
    assert len(run.history) == 35
    assert run.result.evaluations == 35
    assert [x["evaluation"] for x in run.history] == list(range(1, 36))
    assert all(x["current_sensor_count"] == scenario.sensor_budget for x in run.history)
    assert all(b["best_coverage"] + 1e-12 >= a["best_coverage"]
               for a, b in zip(run.history, run.history[1:]))
    assert run.result.weighted_coverage == pytest.approx(run.history[-1]["best_coverage"])
    assert len(run.result.sensors) == scenario.sensor_budget
    assert run.result.weighted_coverage == pytest.approx(coverage(scenario, run.result.sensors))
    assert all(sum(candidate) == scenario.sensor_budget for candidate in run.final_population)


def test_exact_initial_population_budget(scenario):
    result = genetic_algorithm(scenario, seed=33,
                               config=GAConfig(population_size=8, evaluation_budget=8))
    assert result.result.evaluations == 8
    assert result.generations_started == 0
    assert len(result.history) == 8


def test_same_seed_reproducibility(scenario):
    config = GAConfig(population_size=10, evaluation_budget=43,
                      mutation_rate=0.2, elite_count=1)
    a = genetic_algorithm(scenario, seed=42, config=config)
    b = genetic_algorithm(scenario, seed=42, config=config)
    assert a == b


def test_consistent_objective_and_exact_oracle(scenario):
    optimal = exhaustive_optimum(scenario)
    for seed in (42, 1805, 2026, 303):
        ga = genetic_algorithm(scenario, seed=seed,
                               config=GAConfig(population_size=8, evaluation_budget=40))
        assert ga.result.weighted_coverage <= optimal.weighted_coverage + 1e-12
    config = GAConfig(population_size=8, evaluation_budget=32)
    ga = genetic_algorithm(scenario, seed=42, config=config)
    pso = binary_pso(scenario, seed=42,
                     config=BPSOConfig(swarm_size=8, evaluation_budget=32))
    random = random_search(scenario, seed=42, evaluations=32)
    assert ga.result.evaluations == pso.result.evaluations == random.evaluations == 32


@pytest.mark.parametrize("config", [
    GAConfig(population_size=1),
    GAConfig(population_size=20, evaluation_budget=19),
    GAConfig(crossover_rate=-0.1),
    GAConfig(crossover_rate=1.1),
    GAConfig(mutation_rate=-0.1),
    GAConfig(mutation_rate=1.1),
    GAConfig(tournament_size=1),
    GAConfig(tournament_size=21),
    GAConfig(elite_count=20),
    GAConfig(elite_count=-1),
])
def test_config_validation(config):
    with pytest.raises(ValueError):
        config.validate()


def test_main_cli_outputs(tmp_path):
    proc = subprocess.run([
        sys.executable, str(ROOT / "scripts/run_ga.py"),
        "--runs", "3", "--population-size", "8", "--swarm-size", "8",
        "--evaluations", "24", "--output-root", str(tmp_path),
    ], capture_output=True, text=True, timeout=100)
    assert proc.returncode == 0, proc.stderr
    d = tmp_path / "E06_ga"
    for name in ("runs.csv", "convergence_all_runs.csv", "summary.json",
                 "convergence_comparison.png", "final_coverage_boxplot.png",
                 "best_ga_placement.png"):
        assert (d / name).exists()
    summary = json.loads((d / "summary.json").read_text())
    assert summary["matched_evaluation_budget"] == 24
    assert summary["runs"] == 3
    with (d / "runs.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 3 * 3
    assert all(int(r["evaluations"]) == 24 for r in rows)


def test_budget_sweep_cli_outputs(tmp_path):
    proc = subprocess.run([
        sys.executable, str(ROOT / "scripts/run_e06_budget_sweep.py"),
        "--runs", "3", "--population-size", "8", "--swarm-size", "8",
        "--evaluation-budgets", "8", "13", "20", "--output-root", str(tmp_path),
    ], capture_output=True, text=True, timeout=100)
    assert proc.returncode == 0, proc.stderr
    d = tmp_path / "E06_ga"
    for name in ("budget_sweep_runs.csv", "budget_sweep_summary.csv",
                 "budget_sweep_manifest.json", "budget_sweep.png"):
        assert (d / name).exists()
    with (d / "budget_sweep_runs.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 3 * 3
    assert sorted(set(int(x["evaluations"]) for x in rows)) == [8, 13, 20]
