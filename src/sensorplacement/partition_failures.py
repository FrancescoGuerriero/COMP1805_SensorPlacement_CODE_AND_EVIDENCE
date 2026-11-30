"""E21: graph partitions and deterministic cascading outages on historical topologies.

Only network connectivity is historical. Attack endpoints, link failures, routes,
relative weights and sensor deployments are HYPOTHETICAL. Reachable demand has
an unchanging pre-failure denominator: disconnected demands contribute zero.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations, islice
from typing import Iterable

import networkx as nx

from .scenario import AttackPath, Scenario
from .topology_disruption import canonical_link, path_digest


@dataclass(frozen=True)
class PartitionEvent:
    event_id: str
    kind: str
    removed_links: tuple[tuple[str, str], ...]
    scenario: Scenario
    total_pairs: int
    reachable_pairs: int
    components: int
    largest_component_share: float
    reachability_after_each_link: tuple[int, ...]
    components_after_each_link: tuple[int, ...]
    path_sha256: str

    @property
    def reachability(self) -> float:
        return self.reachable_pairs / self.total_pairs


def partition_stats(graph: nx.Graph, entries: tuple[str, ...], targets: tuple[str, ...]):
    """Reachable security source/target demands, not whole-graph connectivity."""
    components=list(nx.connected_components(graph))
    component_for={node:i for i,part in enumerate(components) for node in part}
    reachable=sum(component_for[a]==component_for[b] for a in entries for b in targets)
    return reachable,len(components),max(map(len,components))/len(graph)


def scenario_for_partition(graph: nx.Graph, original: Scenario, *, paths_per_pair: int):
    """Keep ORIGINAL equal pair weights, including pairs now disconnected.

    The sum of path weights equals fraction of entry-target demands still
    reachable. Never renormalise the reachable pairs to 100%: doing that would
    conceal the impact of partitions.
    """
    if paths_per_pair<1:
        raise ValueError('paths_per_pair must be positive')
    if not set(original.eligible+original.entries+original.targets)<=set(graph.nodes):
        raise ValueError('Event graph must retain all original graph nodes')
    total=len(original.entries)*len(original.targets)
    reachable,_,_=partition_stats(graph,original.entries,original.targets)
    rows=[]
    for entry in sorted(original.entries):
        for target in sorted(original.targets):
            if not nx.has_path(graph,entry,target):
                continue
            paths=list(islice(nx.shortest_simple_paths(graph,entry,target),paths_per_pair))
            if not paths:
                raise AssertionError('Reachable pair without a path')
            shortest=len(paths[0])-1
            raw=[1/(1+len(p)-1-shortest) for p in paths]
            denom=sum(raw)
            for nodes,w in zip(paths,raw):
                rows.append(AttackPath(entry,target,tuple(nodes),w/denom/total))
    scenario=Scenario(entries=original.entries, targets=original.targets,
                      eligible=original.eligible,paths=tuple(rows),
                      sensor_budget=original.sensor_budget,
                      path_selection_rule=f'first {paths_per_pair} shortest paths per CONNECTED original pair',
                      weight_rule='FIXED original 1/(entry-target pair count), including zero coverage for disconnected pairs')
    if abs(sum(p.weight for p in rows)-reachable/total)>1e-9:
        raise AssertionError('Reachability-demand accounting mismatch')
    return scenario


def _measure(graph,original,links,paths_per_pair):
    reduced=graph.copy()
    per_step=[];cc_step=[]
    for edge in links:
        if not reduced.has_edge(*edge):
            raise ValueError(f'Attempt to remove missing link: {edge}')
        reduced.remove_edge(*edge)
        r,c,_=partition_stats(reduced,original.entries,original.targets)
        per_step.append(r);cc_step.append(c)
    scenario=scenario_for_partition(reduced,original,paths_per_pair=paths_per_pair)
    reachable,components,largest=partition_stats(reduced,original.entries,original.targets)
    return scenario,reachable,components,largest,tuple(per_step),tuple(cc_step)


def make_events(graph: nx.Graph, original: Scenario, *, paths_per_pair: int=12,
                bridge_count: int=2,cascade_pairs: int=2,triple_count: int=1):
    """Predeclare high-demand-loss single bridges and non-bridge two-edge cuts.

    Dual-cut candidates contain two edges that each preserve connectivity but
    partition the graph jointly. Triple events extend the first dual cut with
    one additional physical link. Ties are deterministic, no optimiser scores
    or test coverage influence the selection.
    """
    if not nx.is_connected(graph):
        raise ValueError('Reference topology must be connected')
    if min(bridge_count,cascade_pairs,triple_count)<0 or paths_per_pair<1:
        raise ValueError('Invalid event selection parameters')
    if set(original.eligible)!=set(graph.nodes)-set(original.entries+original.targets):
        raise ValueError('Invalid original eligible nodes')
    edges=sorted({canonical_link(*e) for e in graph.edges})
    bridges=sorted(canonical_link(*e) for e in nx.bridges(graph))
    nonbridges=sorted(set(edges)-set(bridges))
    total=len(original.entries)*len(original.targets)
    candidates=[]
    for edge in bridges:
        g=graph.copy();g.remove_edge(*edge)
        reached,components,_=partition_stats(g,original.entries,original.targets)
        candidates.append((total-reached,-components,edge))
    # Maximise lost entry-target connectivity; prefer more partitions on ties.
    ranked_bridges=sorted(candidates,key=lambda item:(-item[0],item[1],item[2]))
    selected_bridges=[item[2] for item in ranked_bridges[:bridge_count]]

    pair_candidates=[]
    for a,b in combinations(nonbridges,2):
        g=graph.copy();g.remove_edges_from([a,b])
        if nx.is_connected(g):
            continue
        reached,components,_=partition_stats(g,original.entries,original.targets)
        pair_candidates.append((total-reached,-components,(a,b)))
    ranked_pairs=sorted(pair_candidates,key=lambda item:(-item[0],item[1],item[2]))
    selected_pairs=[item[2] for item in ranked_pairs[:cascade_pairs]]

    requests=[]
    requests.extend((f'bridge_{i:02d}','single_bridge',(edge,)) for i,edge in enumerate(selected_bridges,1))
    requests.extend((f'double_{i:02d}','two_link_cascade',pair) for i,pair in enumerate(selected_pairs,1))
    if triple_count and not selected_pairs:
        raise ValueError('No two-edge nonbridge cuts available to extend')
    for i in range(triple_count):
        prefix=selected_pairs[i % len(selected_pairs)]
        g=graph.copy();g.remove_edges_from(prefix)
        already_reached,already_components,_=partition_stats(g,original.entries,original.targets)
        extensions=[]
        for link in edges:
            if link in prefix:continue
            after=g.copy();after.remove_edge(*link)
            reached,components,_=partition_stats(after,original.entries,original.targets)
            extensions.append((already_reached-reached,components-already_components,link))
        if not extensions:raise ValueError('No available third link')
        # Prefer increased demand loss, then increased fragmentation.
        best=sorted(extensions,key=lambda x:(-x[0],-x[1],x[2]))[0][2]
        requests.append((f'triple_{i+1:02d}','three_link_cascade',prefix+(best,)))
    events=[]
    for event_id,kind,removed in requests:
        scenario,reachable,comps,largest,progress,cc_progress=_measure(graph,original,removed,paths_per_pair)
        if comps<=1:raise AssertionError('Selected event did not partition graph')
        if kind=='two_link_cascade' and cc_progress[0]!=1:
            raise AssertionError('First nonbridge link disconnected the graph')
        events.append(PartitionEvent(event_id,kind,tuple(removed),scenario,total,reachable,comps,largest,progress,cc_progress,path_digest(scenario)))
    if len({e.event_id for e in events})!=len(events):
        raise AssertionError('Duplicate event IDs')
    return tuple(events)
