import math
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from sensorplacement.baselines import (
    random_placement, random_search, degree_placement, greedy_placement,
    exhaustive_optimum,
)
from sensorplacement.scenario import build_scenario, coverage
from sensorplacement.topology import load_topology, lookup_nodes


@pytest.fixture
def prepared():
    graph, _ = load_topology(ROOT / 'data/topologies/Abilene_derived.json')
    s = build_scenario(graph, lookup_nodes(graph, 'Seattle,New York'),
                       lookup_nodes(graph, 'Atlanta,Houston'), 2, 6)
    return graph, s


def test_repeatable_random_placement_and_search(prepared):
    _, s = prepared
    assert random_placement(s, 42) == random_placement(s, 42)
    assert random_search(s, 42, 13) == random_search(s, 42, 13)
    assert random_search(s, 42, 13).evaluations == 13


def test_random_search_never_worse_than_first_draw(prepared):
    _, s = prepared
    for seed in (0, 42, 1805, 2001):
        assert random_search(s, seed, 13).weighted_coverage + 1e-12 >= random_placement(s, seed).weighted_coverage


def test_all_methods_respect_exact_budget_and_objective(prepared):
    graph, s = prepared
    greedy, _ = greedy_placement(s)
    methods = [random_placement(s, 42), random_search(s, 42, 13), degree_placement(graph, s), greedy, exhaustive_optimum(s)]
    for placement in methods:
        assert len(placement.sensors) == s.sensor_budget
        assert len(set(placement.sensors)) == s.sensor_budget
        assert set(placement.sensors) <= set(s.eligible)
        assert math.isclose(placement.weighted_coverage, coverage(s, placement.sensors), abs_tol=1e-12)
        assert 0 <= placement.weighted_coverage <= 1 + 1e-12


def test_greedy_trace_monotonic_and_evaluations(prepared):
    _, s = prepared
    greedy, trace = greedy_placement(s)
    assert [x['step'] for x in trace] == [1, 2]
    assert trace[0]['cumulative_coverage'] <= trace[1]['cumulative_coverage']
    assert all(t['marginal_gain'] >= -1e-12 for t in trace)
    assert greedy.evaluations == len(s.eligible) + len(s.eligible) - 1 == 13
    assert trace[-1]['cumulative_evaluations'] == greedy.evaluations


def test_exact_oracle_gives_proven_small_graph_bound(prepared):
    graph, s = prepared
    optimum = exhaustive_optimum(s)
    assert optimum.evaluations == math.comb(7, 2) == 21
    assert optimum.weighted_coverage == pytest.approx(0.7037723049248054)
    for r in [random_placement(s, 3), degree_placement(graph, s), greedy_placement(s)[0]]:
        assert r.weighted_coverage <= optimum.weighted_coverage + 1e-12


def test_invalid_evaluation_counts_and_oracle_guard(prepared):
    _, s = prepared
    with pytest.raises(ValueError, match='evaluations'):
        random_search(s, seed=1, evaluations=0)
    with pytest.raises(ValueError, match='limit'):
        exhaustive_optimum(s, max_combinations=10)


def test_cli_writes_expected_outputs(tmp_path):
    proc = subprocess.run([
        sys.executable, str(ROOT/'scripts/run_baselines.py'),
        '--random-runs', '3', '--output-root', str(tmp_path),
    ], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    for rel in (
        'E02_random/random_single_runs.csv',
        'E02_random/random_search_equal_budget.csv',
        'E02_random/summary.json',
        'E03_degree/placement.json',
        'E04_greedy/placement.json',
        'E04_greedy/greedy_trace.csv',
        'comparison/exact_optimum_small_graph.json',
        'comparison/baseline_comparison.csv',
        'comparison/baseline_comparison.png',
        'comparison/greedy_placement.png',
        'comparison/experiment_manifest.json',
    ):
        assert (tmp_path / rel).exists(), rel
