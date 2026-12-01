"""Post-hoc resilience evaluation for fixed-cardinality sensor placements.

Failure means removal of exactly one deployed sensor, no replacement or
re-optimisation, while the same hypothetical attack routes/weights remain fixed.
The score is simulated path coverage, NOT measured detection probability.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from math import comb
from statistics import mean

from .scenario import Scenario, coverage


@dataclass(frozen=True)
class FailureProfile:
    sensors: tuple[str, ...]
    nominal_coverage: float
    worst_failure_coverage: float
    mean_failure_coverage: float
    worst_absolute_drop: float
    mean_absolute_drop: float
    worst_failed_sensor: str
    after_failure: tuple[tuple[str, float], ...]


def failure_profile(scenario: Scenario, sensors: tuple[str, ...]) -> FailureProfile:
    if len(sensors) != scenario.sensor_budget:
        raise ValueError("Robustness evaluation requires exactly k deployed sensors")
    if len(set(sensors)) != len(sensors):
        raise ValueError("Sensors must be unique")
    nominal = coverage(scenario, sensors)
    outcomes = tuple((failed, coverage(scenario, tuple(s for s in sensors if s != failed)))
                     for failed in sorted(sensors))
    failed, worst = min(outcomes, key=lambda item: (item[1], item[0]))
    average = mean(value for _, value in outcomes)
    if not (0 <= worst <= average <= nominal + 1e-12 <= 1.000000000001):
        raise AssertionError("Failure should not improve coverage under monotone union coverage")
    return FailureProfile(
        sensors=tuple(sorted(sensors)),
        nominal_coverage=nominal,
        worst_failure_coverage=worst,
        mean_failure_coverage=average,
        worst_absolute_drop=nominal-worst,
        mean_absolute_drop=nominal-average,
        worst_failed_sensor=failed,
        after_failure=outcomes,
    )


@dataclass(frozen=True)
class RobustOracle:
    sensors: tuple[str, ...]
    worst_failure_coverage: float
    nominal_coverage: float
    placements_examined: int
    coverage_calls: int


def exhaustive_robust_optimum(scenario: Scenario, *, max_combinations: int = 2000) -> RobustOracle:
    count = comb(len(scenario.eligible), scenario.sensor_budget)
    if count > max_combinations:
        raise ValueError(f"Robust oracle requires {count} placements, limit {max_combinations}")
    best: FailureProfile | None = None
    for sensors in combinations(sorted(scenario.eligible), scenario.sensor_budget):
        profile = failure_profile(scenario, sensors)
        if best is None or (
            profile.worst_failure_coverage > best.worst_failure_coverage + 1e-12
            or (abs(profile.worst_failure_coverage-best.worst_failure_coverage) <= 1e-12
                and (profile.nominal_coverage > best.nominal_coverage + 1e-12
                     or (abs(profile.nominal_coverage-best.nominal_coverage) <= 1e-12
                         and profile.sensors < best.sensors)))
        ):
            best = profile
    assert best is not None
    return RobustOracle(best.sensors, best.worst_failure_coverage,
                        best.nominal_coverage, count, count*(scenario.sensor_budget+1))
