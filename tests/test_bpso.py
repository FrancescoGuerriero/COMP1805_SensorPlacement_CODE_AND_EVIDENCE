import math
from pathlib import Path
from random import Random
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sensorplacement.bpso import BPSOConfig, _repair_to_k, binary_pso
from sensorplacement.baselines import exhaustive_optimum
from sensorplacement.scenario import build_scenario, coverage
from sensorplacement.topology import load_topology, lookup_nodes


@pytest.fixture
def sample():
    graph, _ = load_topology(ROOT / "data/topologies/Abilene_derived.json")
    scenario = build_scenario(graph, lookup_nodes(graph, "Seattle,New York"),
                              lookup_nodes(graph, "Atlanta,Houston"), 2, 6)
    return scenario


@pytest.mark.parametrize("bits,scores,k", [
    ([1, 1, 1, 0], [0.1, 0.6, 0.4, 0.7], 2),
    ([0, 0, 1, 0], [0.1, 0.6, 0.4, 0.7], 2),
    ([0, 1, 0, 0], [0.1, 0.6, 0.4, 0.7], 4),
])
def test_repair_exact_cardinality(bits, scores, k):
    out = _repair_to_k(bits, scores, k, Random(42))
    assert len(out) == len(bits)
    assert sum(out) == k
    assert set(out) <= {0, 1}


def test_best_history_monotone_and_all_candidates_feasible(sample):
    config = BPSOConfig(swarm_size=8, evaluation_budget=33)
    result = binary_pso(sample, seed=42, config=config)
    assert result.result.evaluations == 33
    assert len(result.history) == 33
    assert [x["evaluation"] for x in result.history] == list(range(1, 34))
    assert all(x["current_sensor_count"] == sample.sensor_budget for x in result.history)
    assert all(b["best_coverage"] + 1e-12 >= a["best_coverage"]
               for a, b in zip(result.history, result.history[1:]))
    assert len(result.result.sensors) == sample.sensor_budget
    assert result.result.weighted_coverage == pytest.approx(coverage(sample, result.result.sensors))
    assert result.result.weighted_coverage == pytest.approx(result.history[-1]["best_coverage"])
    assert all(sum(p) == sample.sensor_budget for p in result.final_positions)


def test_reproducible_by_seed(sample):
    config = BPSOConfig(swarm_size=10, evaluation_budget=31)
    a = binary_pso(sample, seed=1805, config=config)
    b = binary_pso(sample, seed=1805, config=config)
    assert a.result == b.result
    assert a.history == b.history


def test_never_exceeds_exact_optimum(sample):
    optimum = exhaustive_optimum(sample)
    for seed in [5, 42, 1805, 2026]:
        result = binary_pso(sample, seed=seed, config=BPSOConfig(10, 40))
        assert result.result.weighted_coverage <= optimum.weighted_coverage + 1e-12


def test_invalid_configs(sample):
    for config in [BPSOConfig(swarm_size=1), BPSOConfig(20, 19),
                   BPSOConfig(inertia=-0.5), BPSOConfig(cognitive=-1),
                   BPSOConfig(velocity_limit=0)]:
        with pytest.raises(ValueError):
            binary_pso(sample, seed=1, config=config)


def test_zero_social_and_cognitive_allowed(sample):
    cfg = BPSOConfig(swarm_size=3, evaluation_budget=7, cognitive=0, social=0)
    assert binary_pso(sample, seed=1, config=cfg).result.evaluations == 7


def test_runner_writes_outputs(tmp_path):
    p = subprocess.run([
        sys.executable, str(ROOT / "scripts/run_bpso.py"),
        "--runs", "3", "--evaluations", "24", "--swarm-size", "8",
        "--output-root", str(tmp_path),
    ], capture_output=True, text=True, timeout=90)
    assert p.returncode == 0, p.stderr
    output = tmp_path / "E05_bpso"
    for name in ("runs.csv", "convergence_all_runs.csv", "summary.json",
                 "convergence.png", "distribution.png", "best_placement.png"):
        assert (output / name).exists(), name


def test_budget_sweep_cli(tmp_path):
    p = subprocess.run([
        sys.executable, str(ROOT / "scripts/run_e05_budget_sweep.py"),
        "--runs", "3", "--swarm-size", "4",
        "--evaluation-budgets", "4", "7", "12",
        "--output-root", str(tmp_path),
    ], capture_output=True, text=True, timeout=90)
    assert p.returncode == 0, p.stderr
    for name in ("budget_sweep_runs.csv", "budget_sweep_summary.csv",
                 "budget_sweep.png", "budget_sweep_manifest.json"):
        assert (tmp_path / "E05_bpso" / name).exists()
