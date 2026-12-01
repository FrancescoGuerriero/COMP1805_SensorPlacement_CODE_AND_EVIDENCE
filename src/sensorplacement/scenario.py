"""Clearly hypothetical cybersecurity scenarios on real network topology."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import islice
from typing import Iterable
import networkx as nx


@dataclass(frozen=True)
class AttackPath:
    entry: str
    target: str
    nodes: tuple[str, ...]
    weight: float


@dataclass(frozen=True)
class Scenario:
    entries: tuple[str, ...]
    targets: tuple[str, ...]
    eligible: tuple[str, ...]
    paths: tuple[AttackPath, ...]
    sensor_budget: int
    path_selection_rule: str
    weight_rule: str


def build_scenario(
    graph: nx.Graph,
    entries: Iterable[str],
    targets: Iterable[str],
    sensor_budget: int = 2,
    max_paths_per_pair: int = 6,
) -> Scenario:
    entries = tuple(entries)
    targets = tuple(targets)
    if set(entries) & set(targets):
        raise ValueError("Entry points and protected assets cannot overlap")
    if not set(entries + targets) <= set(graph.nodes):
        raise ValueError("Entry or target node not present in graph")
    if max_paths_per_pair < 1:
        raise ValueError("max_paths_per_pair must be positive")
    eligible = tuple(sorted((n for n in graph.nodes if n not in set(entries + targets)), key=str))
    if not 1 <= sensor_budget <= len(eligible):
        raise ValueError("Sensor budget must be between 1 and number of eligible locations")

    # Each source-target pair has equal a-priori importance. Within a pair,
    # shorter candidate paths receive relatively larger hypothetical weights.
    # Weights across a pair sum to one, then globally normalized to one.
    prepared = []
    for entry in sorted(entries):
        for target in sorted(targets):
            paths = list(islice(nx.shortest_simple_paths(graph, entry, target), max_paths_per_pair))
            if not paths:
                raise ValueError(f"No path between {entry} and {target}")
            shortest_hops = len(paths[0]) - 1
            unscaled = [1.0 / (1.0 + (len(p) - 1 - shortest_hops)) for p in paths]
            total = sum(unscaled)
            for path, raw_weight in zip(paths, unscaled):
                if not all(graph.has_edge(u, v) for u, v in zip(path, path[1:])):
                    raise AssertionError("Generated path contains an invalid network link")
                prepared.append(AttackPath(entry, target, tuple(path), raw_weight / total))

    factor = len(entries) * len(targets)
    paths = tuple(AttackPath(p.entry, p.target, p.nodes, p.weight / factor) for p in prepared)
    assert abs(sum(p.weight for p in paths) - 1) < 1e-9

    return Scenario(
        entries=entries,
        targets=targets,
        eligible=eligible,
        paths=paths,
        sensor_budget=sensor_budget,
        path_selection_rule=f"first {max_paths_per_pair} shortest SIMPLE paths per entry-target pair",
        weight_rule="equal weight per entry-target pair; within each pair inverse(1 + additional hops); normalized",
    )


def coverage(scenario: Scenario, sensors: Iterable[str]) -> float:
    sensors = tuple(sensors)
    if len(set(sensors)) != len(sensors):
        raise ValueError("Duplicate sensors supplied")
    if not set(sensors) <= set(scenario.eligible):
        raise ValueError("Sensors must be eligible non-entry/non-target nodes")
    if len(sensors) > scenario.sensor_budget:
        raise ValueError("Sensor budget exceeded")
    selected = set(sensors)
    return sum(p.weight for p in scenario.paths if selected.intersection(p.nodes))
