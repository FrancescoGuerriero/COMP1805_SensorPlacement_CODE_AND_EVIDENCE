"""E23 hypothetical failure-prior sensitivity, with no operational failure-rate claims.

Event profiles are *assumed* category weights; they are not calibrated to network
operator logs or to the CIC-IDS2017 dataset. Training and holdout splits are
separate. Minimax uses the least covered training disruption rather than a prior.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import comb
from itertools import combinations
from statistics import mean
from typing import Iterable
from .scenario import Scenario,coverage

PROFILES = ('uniform','partition_heavy','route_heavy')
CATEGORIES = ('nominal','high_usage','uniform_link','route','bridge','double','triple')

@dataclass(frozen=True)
class Case:
    event_id: str
    category: str
    scenario: Scenario


def validate_cases(cases:Iterable[Case])->tuple[Case,...]:
    items=tuple(cases)
    if not items or len({c.event_id for c in items})!=len(items):
        raise ValueError('Nonempty unique scenarios required')
    first=items[0].scenario
    if any(c.category not in CATEGORIES or c.scenario.eligible!=first.eligible
           or c.scenario.sensor_budget!=first.sensor_budget or
           c.scenario.entries!=first.entries or c.scenario.targets!=first.targets
           for c in items):
        raise ValueError('Invalid case family or incompatible placements')
    return items


def prior_weights(cases:Iterable[Case],profile:str)->tuple[float,...]:
    items=validate_cases(cases)
    if profile not in PROFILES:raise ValueError('Unknown hypothetical prior')
    scales={'nominal':1,'high_usage':1,'uniform_link':1,'route':1,
            'bridge':1,'double':1,'triple':1}
    if profile=='partition_heavy':
        scales.update(bridge=5,double=5,triple=5)
    elif profile=='route_heavy':
        scales.update(route=5)
    raw=[scales[c.category] for c in items]
    total=sum(raw)
    return tuple(v/total for v in raw)


def case_coverages(cases:Iterable[Case],sensors:Iterable[str])->tuple[float,...]:
    items=validate_cases(cases)
    selection=tuple(sensors)
    if len(selection)!=items[0].scenario.sensor_budget:
        raise ValueError('Placement must contain exactly the fixed sensor budget')
    return tuple(float(coverage(c.scenario,selection)) for c in items)


def metric_from_values(values:Iterable[float], weights:Iterable[float],kind:str)->float:
    v=tuple(float(x) for x in values);w=tuple(float(x) for x in weights)
    if not v or len(v)!=len(w) or any(x<0 or x>1+1e-9 for x in v) or any(x<0 for x in w) or abs(sum(w)-1)>1e-9:
        raise ValueError('Invalid coverage/weight vector')
    if kind=='expected':return sum(x*p for x,p in zip(v,w))
    if kind=='minimax':return min(v)
    if kind=='hybrid':return .65*sum(x*p for x,p in zip(v,w))+.35*min(v)
    raise ValueError('Invalid robust objective')


def objective(cases:Iterable[Case],sensors:Iterable[str],kind:str,profile='uniform')->float:
    items=validate_cases(cases)
    return metric_from_values(case_coverages(items,sensors),prior_weights(items,profile),kind)


def exact_optimum(cases:Iterable[Case],kind:str,profile='uniform',*,max_combinations=5000):
    items=validate_cases(cases);base=items[0].scenario
    count=comb(len(base.eligible),base.sensor_budget)
    if count>max_combinations:raise ValueError(f'Exact search exceeds limit: {count}')
    # Search uses precisely the same score as GA and BPSO, no test outcomes.
    winner=None;best=-1.
    for placement in combinations(base.eligible,base.sensor_budget):
        score=objective(items,placement,kind,profile)
        if score>best+1e-12 or (abs(score-best)<=1e-12 and (winner is None or placement<winner)):
            best=score;winner=placement
    return winner,best,count


def random_optimum(cases:Iterable[Case],kind:str,profile:str,*,seed:int,evaluations:int):
    from random import Random
    items=validate_cases(cases);base=items[0].scenario
    if evaluations<1:raise ValueError('Invalid budget')
    rng=Random(seed);winner=None;best=-1.
    for _ in range(evaluations):
        placement=tuple(sorted(rng.sample(base.eligible,base.sensor_budget)))
        score=objective(items,placement,kind,profile)
        if score>best+1e-12 or (abs(score-best)<=1e-12 and (winner is None or placement<winner)):
            winner,best=placement,score
    return winner,best,evaluations
