"""E20: reproducible topology-link outages and hypothetical attack-route shifts.

Real graph edges are from Internet Topology Zoo. Security roles, path preferences,
selected link outage events and attack-route shifts are SIMULATED. No provider
traffic, packet routing, installed IDS or link-failure logs are measured.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import islice
from random import Random
import hashlib
import json

import networkx as nx

from .scenario import AttackPath, Scenario, build_scenario


@dataclass(frozen=True)
class Disruption:
    event_id: str
    event_type: str
    description: str
    scenario: Scenario
    removed_link: tuple[str, str] | None
    event_path_sha256: str
    unaffected_entry_target_pairs: int | None = None


def canonical_link(a: str, b: str) -> tuple[str, str]:
    return tuple(sorted((str(a), str(b))))


def path_digest(scenario: Scenario) -> str:
    paths = [(p.entry, p.target, list(p.nodes), round(p.weight, 14))
             for p in scenario.paths]
    data = json.dumps(paths, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def _shift_scenario(graph: nx.Graph, baseline: Scenario, *, skip: int,
                    max_paths_per_pair: int) -> tuple[Scenario, int]:
    """Model changed attacker route selection: skip shortest routes per pair.

    Where a pair has insufficient alternative paths, keep its available
    shortest route(s); this is documented rather than inventing connectivity.
    All original graph links remain physically present.
    """
    if skip < 1 or max_paths_per_pair < 1:
        raise ValueError('skip and max_paths_per_pair must be positive')
    rows = []
    fallback_count = 0
    for entry in sorted(baseline.entries):
        for target in sorted(baseline.targets):
            candidates = list(islice(nx.shortest_simple_paths(graph, entry, target),
                                     skip + max_paths_per_pair))
            subset = candidates[skip:skip + max_paths_per_pair]
            if not subset:
                subset = candidates[:max_paths_per_pair]
                fallback_count += 1
            shortest_hops = len(subset[0])-1
            raw = [1/(1+(len(p)-1-shortest_hops)) for p in subset]
            denom = sum(raw)
            for nodes, weight in zip(subset, raw):
                rows.append(AttackPath(entry, target, tuple(nodes), weight/denom))
    pairs = len(baseline.entries)*len(baseline.targets)
    paths = tuple(AttackPath(p.entry,p.target,p.nodes,p.weight/pairs) for p in rows)
    if abs(sum(p.weight for p in paths)-1)>1e-9:
        raise AssertionError('Route-shift weights not normalized')
    scenario = Scenario(entries=baseline.entries,targets=baseline.targets,
                        eligible=baseline.eligible,paths=paths,
                        sensor_budget=baseline.sensor_budget,
                        path_selection_rule=f'skip {skip} shortest simple paths per pair, then take next {max_paths_per_pair}; fallback to shortest if unavailable',
                        weight_rule=baseline.weight_rule)
    return scenario, fallback_count


def build_disruptions(graph: nx.Graph, baseline: Scenario, *,
                      max_paths_per_pair: int = 12,
                      high_usage_links: int = 3,
                      uniform_links: int = 3,
                      random_seed: int = 2020,
                      route_skips: tuple[int, ...] = (1, 3)) -> tuple[Disruption, ...]:
    """Disruptions defined *before* optimisation results are examined.

    Only non-bridge physical link outages are tested, to keep all entry-target
    pairs reachable; disconnected cases are explicitly outside this study.
    High-usage links are ranked from pre-event simulated route weights, not
    post-event performance. Uniform events are sampled without replacement
    from remaining non-bridge links, using a recorded seed.
    """
    if not nx.is_connected(graph):
        raise ValueError('Graph must be connected')
    if max_paths_per_pair<1 or high_usage_links<1 or uniform_links<0:
        raise ValueError('Invalid disruption sampling parameters')
    if not route_skips or any(x<1 for x in route_skips) or len(set(route_skips))!=len(route_skips):
        raise ValueError('Route skips must be distinct positive integers')
    if set(baseline.eligible) != set(graph.nodes)-set(baseline.entries+baseline.targets):
        raise ValueError('Baseline eligible nodes do not match topology')

    bridges = {canonical_link(u,v) for u,v in nx.bridges(graph)}
    candidates = sorted({canonical_link(u,v) for u,v in graph.edges} - bridges)
    if len(candidates) < 1:
        raise ValueError('No non-bridge links: cannot run connected single-link failure experiment')
    link_usage = {edge:0.0 for edge in candidates}
    for path in baseline.paths:
        for a,b in zip(path.nodes,path.nodes[1:]):
            edge=canonical_link(a,b)
            if edge in link_usage:
                link_usage[edge] += path.weight
    high_order = sorted(candidates,key=lambda e:(-link_usage[e],e))
    high = high_order[:high_usage_links]
    remaining = [e for e in candidates if e not in high]
    rng = Random(random_seed)
    random_links = sorted(rng.sample(remaining,min(uniform_links,len(remaining))))
    outcomes: list[Disruption] = []
    for group,links in [('high_usage',high),('uniform',random_links)]:
        for j,edge in enumerate(links,1):
            reduced=graph.copy()
            reduced.remove_edge(*edge)
            if not nx.is_connected(reduced):
                raise AssertionError('A sampled non-bridge link unexpectedly disconnected topology')
            scenario=build_scenario(reduced, baseline.entries,baseline.targets,
                                    baseline.sensor_budget,max_paths_per_pair)
            if scenario.eligible != baseline.eligible:
                raise AssertionError('Eligible node mapping changed under link failure')
            outcomes.append(Disruption(f'{group}_{j:02d}', 'nonbridge_link_failure',
                                       f'{group} simulated physical link outage {edge[0]}--{edge[1]}',
                                       scenario,edge,path_digest(scenario)))
    for skip in route_skips:
        scenario,fallback = _shift_scenario(graph,baseline,skip=skip,
                                            max_paths_per_pair=max_paths_per_pair)
        outcomes.append(Disruption(f'route_shift_{skip:02d}','attack_route_shift',
                                    f'Assumed alternate paths skipping {skip} shortest routes per pair; fallback pairs={fallback}',
                                    scenario,None,path_digest(scenario),fallback))
    ids=[e.event_id for e in outcomes]
    if len(ids)!=len(set(ids)):
        raise AssertionError('Duplicate disruption IDs')
    return tuple(outcomes)
