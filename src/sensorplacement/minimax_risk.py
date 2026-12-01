"""E23 scenario weights and maximin fitness for *hypothetical* failure events.

Weights are analyst-chosen scenario probabilities, NOT empirical failure rates.
Both the min (worst) and mean are percentages of original security demand.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite, fsum
from typing import Iterable

from .scenario import Scenario, coverage


@dataclass(frozen=True)
class DistributionScore:
    mean: float
    minimum: float
    weighted: float
    values: tuple[float, ...]


def normalized_weights(weights: Iterable[float]) -> tuple[float, ...]:
    raw=tuple(float(v) for v in weights)
    if not raw or any(not isfinite(v) or v < 0 for v in raw) or fsum(raw) <= 0:
        raise ValueError('Weights must be finite non-negative numbers with positive sum')
    total=fsum(raw)
    return tuple(v/total for v in raw)


def scenario_weights(labels: Iterable[tuple[str,str,Scenario]], regime: str, *, split: str):
    """Precommitted weighting by scenario category; no placement score consulted.

    train: uniform, nominal_focus, bridge_focus, high_usage_focus
    holdout: uniform, route_focus, partition_focus
    """
    items=tuple(labels)
    train_rules={
        'uniform':lambda eid,kind:1,
        'nominal_focus':lambda eid,kind:8 if eid=='nominal' else 1,
        'bridge_focus':lambda eid,kind:5 if eid.startswith('e21_bridge') else 1,
        'high_usage_focus':lambda eid,kind:4 if eid.startswith('e20_high_usage') else 1,
    }
    hold_rules={
        'uniform':lambda eid,kind:1,
        'route_focus':lambda eid,kind:6 if kind=='attack_route_shift' else 1,
        'partition_focus':lambda eid,kind:6 if eid.startswith('e21_') else 1,
    }
    rules=train_rules if split=='train' else hold_rules if split=='holdout' else {}
    if not items or regime not in rules:
        raise ValueError('Invalid split, regime, or no scenarios')
    return normalized_weights(rules[regime](eid,kind) for eid,kind,_ in items)


def score_vector(values: Iterable[float],weights:Iterable[float]) -> DistributionScore:
    vals=tuple(float(v) for v in values)
    probs=normalized_weights(weights)
    if len(vals)!=len(probs) or any(not isfinite(x) or not (-1e-12<=x<=1+1e-12) for x in vals):
        raise ValueError('Invalid scenario score vector')
    return DistributionScore(fsum(vals)/len(vals), min(vals),
                             fsum(v*w for v,w in zip(vals,probs)),vals)


def evaluate(scenarios:Iterable[Scenario], sensors:Iterable[str],weights:Iterable[float]) -> DistributionScore:
    cases=tuple(scenarios)
    if not cases:raise ValueError('No scenarios')
    ref=cases[0]
    if any(s.eligible!=ref.eligible or s.sensor_budget!=ref.sensor_budget or
           s.entries!=ref.entries or s.targets!=ref.targets for s in cases):
        raise ValueError('Inconsistent scenario configurations')
    chosen=tuple(sensors)
    return score_vector((coverage(s,chosen) for s in cases),weights)
