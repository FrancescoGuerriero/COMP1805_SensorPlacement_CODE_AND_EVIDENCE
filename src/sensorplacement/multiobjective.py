"""E19 constrained 3-objective Pareto sensor placement on *simulated* attack routes.

Objectives: maximise nominal weighted-path coverage, maximise minimum coverage
under removal of one deployed sensor, minimise the NUMBER of sensors.
Sensor count is a transparent unit-cost proxy, not a financial estimate.
All archived candidate evaluations, including repeats, count towards budgets.
No CIC-IDS2017 classification or physical-network observations are claimed.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from math import comb, isfinite
from random import Random
from typing import Iterable

from .scenario import Scenario, coverage

EPS = 1e-10


@dataclass(frozen=True)
class ParetoPoint:
    sensors: tuple[str, ...]
    nominal: float
    worst_failure: float
    sensor_count: int

    def as_dict(self) -> dict:
        return {'sensors': ';'.join(self.sensors), 'nominal': self.nominal,
                'worst_failure': self.worst_failure, 'sensor_count': self.sensor_count}


class ParetoEvaluator:
    """Bitmask scoring exactly equivalent to the original path-coverage model."""

    def __init__(self, scenario: Scenario, max_sensors: int):
        if not 1 <= max_sensors <= len(scenario.eligible):
            raise ValueError('Invalid maximum sensor count')
        if scenario.sensor_budget < max_sensors:
            raise ValueError('Scenario budget must permit maximum sensor count')
        self.scenario = scenario
        self.eligible = scenario.eligible
        self.max_sensors = max_sensors
        bits = {name: 1 << i for i, name in enumerate(self.eligible)}
        self.paths = tuple((sum(bits.get(node, 0) for node in path.nodes), path.weight)
                           for path in scenario.paths)
        self.evaluations = 0
        self.coverage_subcalculations = 0

    def assess_mask(self, mask: int) -> ParetoPoint:
        n = len(self.eligible)
        if not isinstance(mask, int) or mask < 1 or mask >= (1 << n):
            raise ValueError('Invalid placement mask')
        k = mask.bit_count()
        if k > self.max_sensors:
            raise ValueError('Placement exceeds maximum sensor count')
        nominal = sum(weight for path_mask, weight in self.paths if mask & path_mask)
        after_failures = [sum(weight for path_mask, weight in self.paths
                              if (mask ^ (1 << i)) & path_mask)
                          for i in range(n) if mask & (1 << i)]
        worst = min(after_failures)
        self.evaluations += 1
        self.coverage_subcalculations += k + 1
        sensors = tuple(self.eligible[i] for i in range(n) if mask & (1 << i))
        return ParetoPoint(sensors, nominal, worst, k)

    def assess(self, sensors: Iterable[str]) -> ParetoPoint:
        sensors = tuple(sensors)
        if len(sensors) != len(set(sensors)) or not set(sensors) <= set(self.eligible):
            raise ValueError('Invalid sensors')
        lookup = {node: i for i, node in enumerate(self.eligible)}
        mask = sum(1 << lookup[s] for s in sensors)
        return self.assess_mask(mask)


def dominates(a: ParetoPoint, b: ParetoPoint) -> bool:
    """Pareto dominance with small tolerance for summed floating point weights."""
    weak = (a.nominal >= b.nominal - EPS and
            a.worst_failure >= b.worst_failure - EPS and
            a.sensor_count <= b.sensor_count)
    strict = (a.nominal > b.nominal + EPS or
              a.worst_failure > b.worst_failure + EPS or
              a.sensor_count < b.sensor_count)
    return weak and strict


def equivalent(a: ParetoPoint, b: ParetoPoint) -> bool:
    return (abs(a.nominal - b.nominal) <= EPS and
            abs(a.worst_failure - b.worst_failure) <= EPS and
            a.sensor_count == b.sensor_count)


def pareto_add(front: list[ParetoPoint], point: ParetoPoint) -> bool:
    """Online Pareto front of unique *objective triples*, with stable ties."""
    for previous in front:
        if dominates(previous, point):
            return False
        if equivalent(previous, point):
            if point.sensors < previous.sensors:
                front.remove(previous)
                break
            return False
    front[:] = [other for other in front if not dominates(point, other)]
    front.append(point)
    return True


def clean_front(points: Iterable[ParetoPoint]) -> list[ParetoPoint]:
    front: list[ParetoPoint] = []
    for point in points:
        pareto_add(front, point)
    return sorted(front, key=lambda p: (p.sensor_count, -p.nominal, -p.worst_failure, p.sensors))


def _non_dominated_layers(points: list[ParetoPoint]) -> list[list[int]]:
    # Small populations only. Equal-objective solutions reside in the same layer.
    remaining = set(range(len(points)))
    layers = []
    while remaining:
        layer = [i for i in sorted(remaining)
                 if not any(dominates(points[j], points[i]) for j in remaining if j != i)]
        if not layer:
            raise AssertionError('Failed to sort Pareto population')
        layers.append(layer)
        remaining.difference_update(layer)
    return layers


def _crowding(points: list[ParetoPoint], indices: list[int]) -> dict[int, float]:
    dist = {i: 0.0 for i in indices}
    if len(indices) <= 2:
        return {i: float('inf') for i in indices}
    for direction, getter in ((1, lambda p: p.nominal),
                              (1, lambda p: p.worst_failure),
                              (-1, lambda p: p.sensor_count)):
        ordered = sorted(indices, key=lambda i: (direction * getter(points[i]), i))
        lo = getter(points[ordered[0]])
        hi = getter(points[ordered[-1]])
        if abs(hi - lo) <= EPS:
            continue
        dist[ordered[0]] = float('inf')
        dist[ordered[-1]] = float('inf')
        for pos in range(1, len(ordered) - 1):
            if isfinite(dist[ordered[pos]]):
                dist[ordered[pos]] += (abs(getter(points[ordered[pos + 1]]) -
                                           getter(points[ordered[pos - 1]])) / abs(hi - lo))
    return dist


def _population_ranks(points: list[ParetoPoint]) -> tuple[dict[int,int], dict[int,float]]:
    ranks: dict[int, int] = {}
    crowds: dict[int, float] = {}
    for rank, indices in enumerate(_non_dominated_layers(points)):
        ranks.update({i: rank for i in indices})
        crowds.update(_crowding(points, indices))
    return ranks, crowds


def _select_survivors(masks: list[int], points: list[ParetoPoint], popsize: int):
    selected: list[int] = []
    for layer in _non_dominated_layers(points):
        if len(selected) + len(layer) <= popsize:
            selected.extend(layer)
        else:
            crowd = _crowding(points, layer)
            chosen = sorted(layer, key=lambda i: (-crowd[i], masks[i], i))
            selected.extend(chosen[:popsize - len(selected)])
            break
    return [masks[i] for i in selected], [points[i] for i in selected]


def _repair_mask(mask: int, max_sensors: int, dimensions: int, rng: Random) -> int:
    mask &= (1 << dimensions) - 1
    if not mask:
        mask = 1 << rng.randrange(dimensions)
    if mask.bit_count() > max_sensors:
        chosen = [i for i in range(dimensions) if mask & (1 << i)]
        for pos in rng.sample(chosen, len(chosen) - max_sensors):
            mask ^= 1 << pos
    assert 1 <= mask.bit_count() <= max_sensors
    return mask


@dataclass(frozen=True)
class ParetoRun:
    front: tuple[ParetoPoint, ...]
    evaluations: int
    coverage_subcalculations: int
    history: tuple[dict, ...]


def nsga2(scenario: Scenario, *, seed: int, max_sensors: int = 3,
          population_size: int = 24, evaluation_budget: int = 400,
          crossover_rate: float = 0.8, mutation_rate: float | None = None) -> ParetoRun:
    """Elitist NSGA-II-style run, maintaining an all-evaluations Pareto archive.

    Distinct from standard continuous NSGA-II: variable-cardinality bit mask,
    feasible repair, and a complete Pareto archive of all evaluated candidates.
    The final partial generation is still evaluated and archived, not dropped.
    """
    if population_size < 4 or evaluation_budget < population_size:
        raise ValueError('Population >=4 and evaluation budget >= population required')
    if not 0 <= crossover_rate <= 1:
        raise ValueError('Invalid crossover rate')
    n = len(scenario.eligible)
    if mutation_rate is None:
        mutation_rate = 1.0 / n
    if not 0 <= mutation_rate <= 1:
        raise ValueError('Invalid mutation rate')
    evaluator = ParetoEvaluator(scenario, max_sensors)
    rng = Random(seed)
    masks: list[int] = []
    points: list[ParetoPoint] = []
    archive: list[ParetoPoint] = []
    history: list[dict] = []

    def evaluate(mask: int) -> ParetoPoint:
        item = evaluator.assess_mask(mask)
        pareto_add(archive, item)
        history.append({'evaluation': evaluator.evaluations,
                        'front_size': len(archive),
                        'candidate_count': item.sensor_count,
                        'nominal': item.nominal, 'worst_failure': item.worst_failure})
        return item

    for _ in range(population_size):
        k = rng.randint(1, max_sensors)
        mask = sum(1 << j for j in rng.sample(range(n), k))
        masks.append(mask)
        points.append(evaluate(mask))

    while evaluator.evaluations < evaluation_budget:
        ranks, crowd = _population_ranks(points)
        new_masks = []
        new_points = []
        while len(new_masks) < population_size and evaluator.evaluations < evaluation_budget:
            def pick() -> int:
                a, b = rng.sample(range(len(points)), 2)
                return min((a,b), key=lambda i: (ranks[i], -crowd[i], masks[i], i))
            i, j = pick(), pick()
            x, y = masks[i], masks[j]
            if rng.random() < crossover_rate:
                take = rng.getrandbits(n)
                offspring = (x & take) | (y & (~take & ((1 << n) - 1)))
            else:
                offspring = x
            for bit in range(n):
                if rng.random() < mutation_rate:
                    offspring ^= 1 << bit
            offspring = _repair_mask(offspring, max_sensors, n, rng)
            new_masks.append(offspring)
            new_points.append(evaluate(offspring))
        masks, points = _select_survivors(masks + new_masks, points + new_points, population_size)
    return ParetoRun(tuple(clean_front(archive)), evaluator.evaluations,
                     evaluator.coverage_subcalculations, tuple(history))


def pareto_random_search(scenario: Scenario, *, seed: int, max_sensors: int = 3,
                         evaluation_budget: int = 400) -> ParetoRun:
    if evaluation_budget < 1:
        raise ValueError('evaluation_budget must be positive')
    evaluator = ParetoEvaluator(scenario, max_sensors)
    rng = Random(seed)
    front: list[ParetoPoint] = []
    history = []
    for _ in range(evaluation_budget):
        k = rng.randint(1, max_sensors)
        mask = sum(1 << j for j in rng.sample(range(len(scenario.eligible)), k))
        point = evaluator.assess_mask(mask)
        pareto_add(front, point)
        history.append({'evaluation': evaluator.evaluations, 'front_size': len(front),
                        'candidate_count': point.sensor_count,
                        'nominal': point.nominal, 'worst_failure': point.worst_failure})
    return ParetoRun(tuple(clean_front(front)), evaluator.evaluations,
                     evaluator.coverage_subcalculations, tuple(history))


def exhaustive_pareto(scenario: Scenario, *, max_sensors: int = 3,
                      max_combinations: int = 50_000) -> ParetoRun:
    count = sum(comb(len(scenario.eligible), k) for k in range(1, max_sensors + 1))
    if count > max_combinations:
        raise ValueError(f'Exact search requires {count:,} placements, limit {max_combinations:,}')
    evaluator = ParetoEvaluator(scenario, max_sensors)
    front: list[ParetoPoint] = []
    for k in range(1, max_sensors + 1):
        for indices in combinations(range(len(scenario.eligible)), k):
            mask = sum(1 << i for i in indices)
            pareto_add(front, evaluator.assess_mask(mask))
    return ParetoRun(tuple(clean_front(front)), evaluator.evaluations,
                     evaluator.coverage_subcalculations, ())


def hypervolume(front: Iterable[ParetoPoint], max_sensors: int) -> float:
    """Exactly compute normalized 3-D dominated volume, ref (0,0,unit cost).

    Unit-cost axis is an integer grid with weight 1/max_sensors per possible
    deployment-count threshold. In each slice, a 2-D rectangle union gives
    area in nominal x worst-failure coverage (both 0..1).
    """
    points = list(front)
    if not 1 <= max_sensors:
        raise ValueError('Invalid maximum sensor count')
    for p in points:
        if not (1 <= p.sensor_count <= max_sensors and 0 <= p.nominal <= 1+EPS and
                0 <= p.worst_failure <= 1+EPS):
            raise ValueError('Out-of-domain Pareto point')
    total = 0.0
    for max_cost in range(1, max_sensors + 1):
        active = [p for p in points if p.sensor_count <= max_cost]
        prev = 0.0
        area = 0.0
        for x in sorted({max(0.0, min(1.0, p.nominal)) for p in active}):
            y = max((p.worst_failure for p in active if p.nominal >= x-EPS), default=0.0)
            area += (x-prev) * max(0.0,min(1.0,y))
            prev = x
        total += area / max_sensors
    return total


def front_coverage(front: Iterable[ParetoPoint], exact: Iterable[ParetoPoint]) -> float:
    """Fraction of unique exact Pareto *objective triples* discovered."""
    observed, reference = list(front), list(exact)
    if not reference:
        raise ValueError('Exact reference front required')
    return sum(any(equivalent(p, r) for p in observed) for r in reference) / len(reference)


def verify_against_original(scenario: Scenario, point: ParetoPoint) -> None:
    nominal = coverage(scenario, point.sensors)
    worst = min(coverage(scenario, tuple(s for s in point.sensors if s != failed))
                for failed in point.sensors)
    if abs(nominal-point.nominal) > EPS or abs(worst-point.worst_failure) > EPS:
        raise AssertionError('Bitmask evaluator differs from canonical model')
