"""E20 graph disruption and adaptive placement checks."""
from __future__ import annotations

import csv
import json
import math
import shutil
import sys
from pathlib import Path

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.topology_disruption import build_disruptions,path_digest
from sensorplacement.baselines import exhaustive_optimum
from run_e20_topology_disruption import execute,paired_seed_bootstrap
from run_e20_evidence_check import verify


def tiny():
    g=nx.cycle_graph(8)
    g=nx.relabel_nodes(g,str)
    g.add_edge('2','6')
    return g,build_scenario(g,['0'],['4'],sensor_budget=2,max_paths_per_pair=4)


def test_link_disruptions_connected_paths_and_no_bridge():
    g,s=tiny()
    g.add_edge('7','8')  # bridge edge, excluded from selected link outages
    s=build_scenario(g,['0'],['4'],sensor_budget=2,max_paths_per_pair=4)
    events=build_disruptions(g,s,max_paths_per_pair=4,high_usage_links=2,
                              uniform_links=2,route_skips=(1,2))
    assert len(events)==6
    for e in events:
        assert set(e.scenario.eligible)==set(s.eligible)
        assert sum(p.weight for p in e.scenario.paths)==pytest.approx(1)
        assert all(0 <= coverage(e.scenario, sensors)<=1 for sensors in (('1','2'),('3','5')))
        if e.removed_link:
            assert e.removed_link != ('7','8')
            h=g.copy();h.remove_edge(*e.removed_link)
            assert nx.is_connected(h)
            assert all(all(h.has_edge(u,v) for u,v in zip(p.nodes,p.nodes[1:])) for p in e.scenario.paths)
        else:
            assert all(all(g.has_edge(u,v) for u,v in zip(p.nodes,p.nodes[1:])) for p in e.scenario.paths)


def test_event_sampling_deterministic_and_seed_sensitive():
    g,s=tiny()
    a=build_disruptions(g,s,max_paths_per_pair=4,high_usage_links=1,uniform_links=2,
                        random_seed=42,route_skips=(1,))
    b=build_disruptions(g,s,max_paths_per_pair=4,high_usage_links=1,uniform_links=2,
                        random_seed=42,route_skips=(1,))
    assert a==b and len(a)==4
    assert all(e.event_path_sha256==path_digest(e.scenario) for e in a)
    assert a[-1].scenario.paths!=s.paths


def test_event_rebuild_fails_on_invalid_inputs():
    g,s=tiny()
    with pytest.raises(ValueError):build_disruptions(g,s,route_skips=(1,1))
    with pytest.raises(ValueError):build_disruptions(g,s,high_usage_links=0)
    with pytest.raises(ValueError):build_disruptions(nx.path_graph(['0','1','2','3','4']),
                                    build_scenario(nx.path_graph(['0','1','2','3','4']),['0'],['4'],1))


def test_exact_oracle_remains_upper_bound_after_disruption():
    g,s=tiny()
    for d in build_disruptions(g,s,max_paths_per_pair=4,high_usage_links=1,
                               uniform_links=1,route_skips=(1,)):
        oracle=exhaustive_optimum(d.scenario)
        assert oracle.evaluations==math.comb(len(s.eligible),s.sensor_budget)
        assert coverage(d.scenario, s.eligible[:2])<=oracle.weighted_coverage+1e-12


def test_seed_cluster_bootstrap():
    mean,lo,hi=paired_seed_bootstrap([.1]*10,seed=1,reps=100)
    assert mean==pytest.approx(.1) and lo==pytest.approx(.1) and hi==pytest.approx(.1)
    with pytest.raises(ValueError):paired_seed_bootstrap([1],seed=1)


def test_end_to_end_small_run_with_full_integrity_check(tmp_path):
    out=tmp_path/'E20'
    manifest=execute(['--topologies','Aarnet','--runs','2','--evaluations','30',
                      '--population-size','10','--high-usage-links','1','--uniform-links','1',
                      '--route-skips','1','--bootstrap','100',
                      '--output-root',str(out)])
    assert manifest['number_of_event_scenarios']==3
    assert manifest['unique_baseline_optimisation_runs']==6
    assert manifest['adaptive_optimisation_runs']==18
    assert manifest['total_stochastic_objective_evaluations']==720
    result=verify(ROOT,out)
    assert result['post_event_runs']==18
    with (out/'runs.csv').open(newline='') as f:r=list(csv.DictReader(f))
    assert len(r)==18 and all(row['post_static_optimisation_evaluations']=='0' for row in r)
    assert all(float(row['post_safe_coverage'])>=float(row['post_static_coverage']) for row in r)
    assert all(float(row['post_safe_coverage'])>=float(row['post_adaptive_coverage']) for row in r)
    assert (out/'adaptive_recovery.png').stat().st_size>0


def test_evidence_checksum_tampering_is_rejected(tmp_path):
    out=tmp_path/'invalid'
    out.mkdir()
    source=ROOT/'results/E20_topology_disruption'
    if not source.exists():
        pytest.skip('Complete E20 output not generated yet')
    for fn in ('manifest.json','runs.csv','summary.csv','events.csv','deterministic_references.csv','paired_bootstrap.csv'):
        shutil.copy2(source/fn,out/fn)
    with (out/'summary.csv').open('a') as f:f.write('CORRUPTED')
    with pytest.raises(ValueError,match='hash mismatch'):
        verify(ROOT,out)
