"""E22 pre-disruption, scenario-based sensor placement (not field risk estimates).

Fixed historical graph connectivity; routes, outage events and event frequencies
are hypothetical. Scenario weights are UNIFORM BY DESIGN, not failure rates.
The lower-tail mean is a lower-tail CVaR analogue for coverage maximisation.
"""
from __future__ import annotations
from dataclasses import dataclass
from itertools import combinations
from math import ceil, comb
from random import Random
from statistics import mean
from typing import Callable, Iterable

from .scenario import Scenario, coverage


@dataclass(frozen=True)
class RiskMetrics:
    mean_coverage: float
    lower_tail_coverage: float
    worst_coverage: float
    objective: float
    scenario_values: tuple[float, ...]


def risk_metrics(scenarios: Iterable[Scenario], sensors: Iterable[str], *,
                 tail_fraction: float = .25, tail_weight: float = .35) -> RiskMetrics:
    """Risk objective = (1-tail_weight)*mean + tail_weight*lower-tail mean.

    Each event contributes one scenario, equally weighted. A partition's
    disconnected demand remains zero because E21 normalises by ORIGINAL demand.
    """
    cases = tuple(scenarios)
    if not cases or not 0 < tail_fraction <= 1 or not 0 <= tail_weight <= 1:
        raise ValueError('Invalid scenarios or risk weights')
    reference = cases[0]
    if any(c.eligible != reference.eligible or c.sensor_budget != reference.sensor_budget
           or c.entries != reference.entries or c.targets != reference.targets for c in cases):
        raise ValueError('Inconsistent topology/sensor eligibility in scenarios')
    chosen = tuple(sensors)
    values = tuple(float(coverage(case,chosen)) for case in cases)
    n_tail = max(1,ceil(len(values)*tail_fraction - 1e-12))
    tail = mean(sorted(values)[:n_tail])
    avg = mean(values)
    return RiskMetrics(avg,tail,min(values),(1-tail_weight)*avg+tail_weight*tail,values)


def exact_risk_optimum(scenarios: Iterable[Scenario], *,tail_fraction=.25,
                       tail_weight=.35, max_combinations=5000):
    cases=tuple(scenarios)
    if not cases:
        raise ValueError('Missing scenarios')
    first=cases[0]
    count=comb(len(first.eligible),first.sensor_budget)
    if count>max_combinations:
        raise ValueError(f'Exact search of {count} combinations exceeds limit')
    best=None; winner=None
    for sensors in combinations(first.eligible,first.sensor_budget):
        score=risk_metrics(cases,sensors,tail_fraction=tail_fraction,tail_weight=tail_weight)
        if best is None or score.objective>best.objective+1e-12 or (
            abs(score.objective-best.objective)<=1e-12 and sensors<winner):
            best=score;winner=sensors
    return winner,best,count


def greedy_risk(scenarios: Iterable[Scenario], *,tail_fraction=.25,tail_weight=.35):
    """Greedy constrained-k risk baseline; charges every scenario evaluation.

    Uses partial placements (fewer than k); risk_metric's coverage is valid on
    these. The returned result includes candidate evaluations, not dataset calls.
    """
    cases=tuple(scenarios)
    if not cases:raise ValueError('Missing scenarios')
    original=cases[0];chosen=[];evals=0
    for _ in range(original.sensor_budget):
        scored=[]
        for node in original.eligible:
            if node in chosen:continue
            proposed=tuple(sorted(chosen+[node]))
            metrics=risk_metrics(cases,proposed,tail_fraction=tail_fraction,tail_weight=tail_weight)
            evals+=1
            scored.append((-metrics.objective,proposed,node))
        _,_,node=min(scored)
        chosen.append(node)
    return tuple(sorted(chosen)), risk_metrics(cases,chosen,tail_fraction=tail_fraction,tail_weight=tail_weight),evals


def random_risk(scenarios: Iterable[Scenario], *,seed:int,evaluations:int,
                tail_fraction=.25,tail_weight=.35):
    cases=tuple(scenarios)
    if not cases or evaluations<1:raise ValueError('Invalid inputs')
    original=cases[0];rng=Random(seed);best=None;winner=None
    for _ in range(evaluations):
        selected=tuple(sorted(rng.sample(original.eligible,original.sensor_budget)))
        metrics=risk_metrics(cases,selected,tail_fraction=tail_fraction,tail_weight=tail_weight)
        if best is None or metrics.objective>best.objective+1e-12 or (
            abs(metrics.objective-best.objective)<=1e-12 and selected<winner):
            winner,best=selected,metrics
    return winner,best,evaluations
