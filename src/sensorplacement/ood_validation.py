"""E25 independently generated training/test disruptions on NEW historical topologies.

Source topologies are historical graph snapshots, NOT operational networks.
All security endpoints, demand profiles, failure events, and route weights are
synthetic. Event selection depends only on graph structure and a fixed seed;
placement scores never influence event choice.
"""
from __future__ import annotations
from dataclasses import replace
from random import Random
import networkx as nx
from .scenario import AttackPath, Scenario
from .partition_failures import scenario_for_partition, partition_stats
from .topology_disruption import canonical_link, path_digest


def skew_demand(base: Scenario, profile: str) -> Scenario:
    """Unseen flow-demand shifts, without changing underlying physical edges."""
    pairs=sorted((a,b) for a in base.entries for b in base.targets)
    if len(pairs)<3: raise ValueError('Need three or more traffic pairs')
    forkey={"train_head":set(pairs[:3]),"test_tail":set(pairs[-3:]),"test_middle":set(pairs[3:6])}
    if profile not in forkey:raise ValueError(profile)
    emphasis=forkey[profile]
    factor={p:(3.0 if profile=='train_head' else 5.0) if p in emphasis else 1.0 for p in pairs}
    weighted=[(path,path.weight*factor[path.entry,path.target]) for path in base.paths]
    denom=sum(w for _,w in weighted)
    if denom<=0:raise AssertionError('No baseline demand')
    paths=tuple(AttackPath(p.entry,p.target,p.nodes,w/denom) for p,w in weighted)
    return replace(base,paths=paths,weight_rule='Assumed new source-target demand mix: '+profile)


def ood_events(graph: nx.Graph, base: Scenario, *, seed: int, paths_per_pair: int):
    """Six development and eight holdout cases with unique coverage scenarios.

    Candidate failures are generated from a recorded seeded shuffle. We reject
    outages that yield the IDENTICAL path distribution to an earlier event;
    selection never uses the sensor placements or any optimiser results.
    """
    if paths_per_pair<1 or not nx.is_connected(graph):raise ValueError('Invalid event input')
    rng=Random(seed)
    edges=sorted(canonical_link(u,v) for u,v in graph.edges())
    bridges=sorted(canonical_link(u,v) for u,v in nx.bridges(graph))
    nonbridges=sorted(set(edges)-set(bridges))
    if len(nonbridges)<5 or len(edges)<12:raise ValueError('Insufficient event diversity')
    singles_non=[(e,) for e in nonbridges];rng.shuffle(singles_non)
    singles_bridge=[(e,) for e in bridges];rng.shuffle(singles_bridge)
    # Pre-defined candidate pool, with deterministic fallback if insufficient.
    doubles=list(__import__('itertools').combinations(edges,2));rng.shuffle(doubles)
    triples=list(__import__('itertools').combinations(edges,3));rng.shuffle(triples)
    used_edge_sets=set();digests={path_digest(base)}
    def pick(label,pool,fallback=()):
        for removed in list(pool)+list(fallback):
            key=frozenset(removed)
            if key in used_edge_sets:continue
            graph_after=graph.copy();graph_after.remove_edges_from(removed)
            sc=scenario_for_partition(graph_after,base,paths_per_pair=paths_per_pair)
            digest=path_digest(sc)
            if digest in digests:continue
            used_edge_sets.add(key);digests.add(digest)
            reachable,components,_=partition_stats(graph_after,base.entries,base.targets)
            return {'event_id':label,'kind':'link_failure','removed_links':tuple(removed),
                    'scenario':sc,'reachable_pairs':reachable,'components':components}
        raise ValueError(f'Cannot generate meaningful distinct event: {label}')
    base_record={'event_id':'train_nominal','kind':'nominal','removed_links':(),
                 'scenario':base,'reachable_pairs':len(base.entries)*len(base.targets),'components':1}
    train=[base_record]
    train.append(pick('train_single_a',singles_non))
    train.append(pick('train_single_b',singles_non))
    train.append(pick('train_bridge',singles_bridge,singles_non))
    train.append(pick('train_double',doubles))
    demand_train=skew_demand(base,'train_head')
    if path_digest(demand_train) in digests:raise AssertionError('Demand training profile repeated')
    digests.add(path_digest(demand_train))
    train.append({'event_id':'train_demand','kind':'demand_shift','removed_links':(),
                  'scenario':demand_train,'reachable_pairs':len(base.entries)*len(base.targets),'components':1})
    test=[pick('test_single_a',singles_non),pick('test_single_b',singles_non),
          pick('test_bridge',singles_bridge,singles_non),
          pick('test_double_a',doubles),pick('test_double_b',doubles),
          pick('test_triple',triples)]
    for kind in ('test_tail','test_middle'):
        sc=skew_demand(base,kind)
        if path_digest(sc) in digests:raise AssertionError('Repeated holdout demand scenario')
        digests.add(path_digest(sc))
        test.append({'event_id':kind,'kind':'unseen_demand_shift','removed_links':(),
                     'scenario':sc,'reachable_pairs':len(base.entries)*len(base.targets),'components':1})
    if len(train)!=6 or len(test)!=8 or len(digests)!=14:
        raise AssertionError('Wrong split or repeated path distribution')
    return train,test
