"""Transparent baselines for weighted attack-path sensor placement.

All algorithms enforce exactly k deployed sensors. Since the path weights in
this scenario are nonnegative, using k sensors is never worse than using fewer.
The exact solver is intended for *small-graph verification*, not scaling tests.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from random import Random

import networkx as nx

from .scenario import Scenario, coverage


@dataclass(frozen=True)
class PlacementResult:
    method: str
    sensors: tuple[str, ...]
    weighted_coverage: float
    evaluations: int
    seed: int | None = None


def _result(method: str, scenario: Scenario, selected: tuple[str, ...],
            evaluations: int, seed: int | None = None) -> PlacementResult:
    assert len(selected) == scenario.sensor_budget
    assert set(selected) <= set(scenario.eligible)
    return PlacementResult(method, selected, coverage(scenario, selected), evaluations, seed)


def random_placement(scenario: Scenario, seed: int) -> PlacementResult:
    """One uniformly sampled feasible k-location placement (one evaluation)."""
    rng = Random(seed)
    selected = tuple(sorted(rng.sample(scenario.eligible, scenario.sensor_budget), key=str))
    return _result("E02_random_single", scenario, selected, 1, seed)


def random_search(scenario: Scenario, seed: int, evaluations: int) -> PlacementResult:
    """Best-of-N uniform random search, including repeats in evaluation count."""
    if evaluations < 1:
        raise ValueError("evaluations must be >= 1")
    rng = Random(seed)
    best: tuple[str, ...] | None = None
    best_cov = -1.0
    for _ in range(evaluations):
        candidate = tuple(sorted(rng.sample(scenario.eligible, scenario.sensor_budget), key=str))
        value = coverage(scenario, candidate)
        if value > best_cov + 1e-12 or (abs(value - best_cov) <= 1e-12 and (best is None or candidate < best)):
            best, best_cov = candidate, value
    assert best is not None
    return PlacementResult("E02_random_search", best, best_cov, evaluations, seed)


def degree_placement(graph: nx.Graph, scenario: Scenario) -> PlacementResult:
    """Select the k highest-degree eligible nodes; resolve ties by node ID."""
    if not set(scenario.eligible) <= set(graph.nodes):
        raise ValueError("Eligible nodes missing from graph")
    ordered = sorted(scenario.eligible, key=lambda n: (-graph.degree[n], str(n)))
    selected = tuple(sorted(ordered[:scenario.sensor_budget], key=str))
    return _result("E03_degree", scenario, selected, 1)


def greedy_placement(scenario: Scenario) -> tuple[PlacementResult, list[dict]]:
    """Iteratively add the node giving the largest marginal weighted coverage.

    Ties break on node ID. One coverage invocation is counted as an objective
    evaluation. Counts k*m - k(k-1)/2 if all candidates are tested each step.
    """
    chosen: list[str] = []
    available = set(scenario.eligible)
    trace: list[dict] = []
    current = 0.0
    evaluations = 0

    for step in range(1, scenario.sensor_budget + 1):
        best_node = None
        best_total = -1.0
        for node in sorted(available, key=str):
            test_total = coverage(scenario, tuple(chosen) + (node,))
            evaluations += 1
            if test_total > best_total + 1e-12:
                best_total = test_total
                best_node = node
        assert best_node is not None
        chosen.append(best_node)
        available.remove(best_node)
        trace.append({
            "step": step,
            "selected_node": best_node,
            "marginal_gain": best_total - current,
            "cumulative_coverage": best_total,
            "cumulative_evaluations": evaluations,
        })
        current = best_total

    selected = tuple(sorted(chosen, key=str))
    # Reuse the score from the final greedy selection rather than adding an
    # uncounted coverage evaluation. This keeps the evaluation budget exact.
    return PlacementResult("E04_greedy", selected, current, evaluations), trace


def exhaustive_optimum(scenario: Scenario, max_combinations: int = 100_000) -> PlacementResult:
    """Exact optimum for small benchmarks. Aborts before expensive enumeration."""
    from math import comb
    count = comb(len(scenario.eligible), scenario.sensor_budget)
    if count > max_combinations:
        raise ValueError(f"Exact search needs {count:,} combinations; limit is {max_combinations:,}")
    best: tuple[str, ...] | None = None
    best_cov = -1.0
    num_evaluations = 0
    for candidate in combinations(sorted(scenario.eligible, key=str), scenario.sensor_budget):
        value = coverage(scenario, candidate)
        num_evaluations += 1
        if value > best_cov + 1e-12:
            best, best_cov = candidate, value
    assert best is not None
    return PlacementResult("small_graph_exact_oracle", best, best_cov, num_evaluations)
