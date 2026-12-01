"""E21 tests: partition accounting, failure generation, evidence verification."""
import csv
import json
import math
import shutil
import sys
from pathlib import Path

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.partition_failures import (partition_stats,scenario_for_partition,make_events)
from sensorplacement.baselines import exhaustive_optimum
from sensorplacement.topology import load_topology,lookup_nodes
from run_e07_larger_topologies import SCENARIOS
from run_e21_partition_cascades import execute
from run_e21_evidence_check import verify


def simple():
    g=nx.cycle_graph(9)
    return nx.relabel_nodes(g,str)


def test_partition_demand_denominator_is_not_renormalised():
    g=nx.path_graph(['0','1','2','3','4','5'])
    original=build_scenario(g,entries=['0','5'],targets=['2','3'],sensor_budget=1,max_paths_per_pair=3)
    reduced=g.copy();reduced.remove_edge('1','2')
    post=scenario_for_partition(reduced,original,paths_per_pair=3)
    assert partition_stats(reduced,original.entries,original.targets)[:2]==(2,2)
    assert sum(p.weight for p in post.paths)==pytest.approx(.5)
    assert coverage(post,('4',))<=.5
    assert exhaustive_optimum(post).weighted_coverage<=.5


def test_fully_disconnected_original_pair_has_zero_demand():
    g=nx.path_graph(['0','1','2','3'])
    original=build_scenario(g,['0'],['3'],sensor_budget=1)
    reduced=g.copy();reduced.remove_edge('1','2')
    post=scenario_for_partition(reduced,original,paths_per_pair=2)
    assert post.paths==()
    assert coverage(post,('1',))==0
    assert exhaustive_optimum(post).weighted_coverage==0


def test_scenario_rejects_invalid_path_cap():
    g=simple();s=build_scenario(g,['0'],['4'],2)
    with pytest.raises(ValueError):scenario_for_partition(g,s,paths_per_pair=0)


def test_two_link_cuts_are_individually_nonbridges():
    g=simple();g.add_edge('2','6')
    s=build_scenario(g,['0'],['4'],2,4)
    # Add a leaf to produce a bridge event alongside genuine two-link cuts.
    g.add_edge('8','9');s=build_scenario(g,['0'],['4'],2,4)
    events=make_events(g,s,paths_per_pair=4,bridge_count=1,cascade_pairs=2,triple_count=1)
    assert len(events)==4
    for e in events:
        assert e.components>1
        assert sum(p.weight for p in e.scenario.paths)==pytest.approx(e.reachability)
        assert e.path_sha256
        if e.kind=='two_link_cascade':
            assert e.components_after_each_link[0]==1
            assert e.components_after_each_link[-1]>1
        if e.kind=='three_link_cascade':
            assert len(e.removed_links)==3
            assert e.components_after_each_link[0]==1
    assert any(e.kind=='single_bridge' for e in events)


def test_events_reproduce_exactly_and_never_exceed_reachable_demand():
    for name,spec in SCENARIOS.items():
        g,_=load_topology(ROOT/'data/topologies'/f'{name}_derived.json')
        s=build_scenario(g,lookup_nodes(g,spec['entries']),lookup_nodes(g,spec['targets']),spec['k'],4)
        first=make_events(g,s,paths_per_pair=4,bridge_count=1,cascade_pairs=1,triple_count=1)
        again=make_events(g,s,paths_per_pair=4,bridge_count=1,cascade_pairs=1,triple_count=1)
        assert first==again
        for e in first:
            oracle=exhaustive_optimum(e.scenario,max_combinations=2000)
            assert oracle.weighted_coverage<=e.reachability+1e-9
            assert e.total_pairs==len(s.entries)*len(s.targets)


def test_make_events_rejects_invalid_or_already_partitioned_graph():
    g=simple();s=build_scenario(g,['0'],['4'],2)
    with pytest.raises(ValueError):make_events(g,s,bridge_count=-1)
    h=g.copy();h.remove_edges_from([('0','1'),('0','8')])
    with pytest.raises(ValueError,match='connected'):
        make_events(h,s)


def test_end_to_end_smoke_and_integrity_check(tmp_path):
    out=tmp_path/'E21'
    m=execute(['--topologies','Aarnet','--runs','2','--evaluations','30',
               '--population-size','10','--bridge-count','1','--cascade-pairs','1',
               '--triple-count','1','--bootstrap','100','--output-root',str(out)])
    assert m['total_events']==3
    assert m['post_event_stochastic_runs']==18
    assert m['total_stochastic_fitness_evaluations']==720
    assert verify(ROOT,out)['status']=='PASS'
    with (out/'runs.csv').open(newline='') as f:rows=list(csv.DictReader(f))
    assert len(rows)==18
    assert all(float(row['safe_monitored_demand'])>=float(row['frozen_monitored_demand']) for row in rows)
    assert all(float(row['safe_monitored_demand'])<=float(row['reachable_demand'])+1e-9 for row in rows)
    assert (out/'partition_recovery.png').stat().st_size>1000


def test_tampered_evidence_fails_validation(tmp_path):
    out=tmp_path/'corrupt'
    out.mkdir()
    source=ROOT/'results/E21_partition_cascades'
    if not source.exists():pytest.skip('E21 full result run is not packaged')
    for name in ('manifest.json','runs.csv','events.csv','deterministic_references.csv',
                 'original_references.csv','summary.csv','paired_bootstrap.csv','partition_recovery.png'):
        shutil.copy2(source/name,out/name)
    with (out/'summary.csv').open('a',encoding='utf8') as f:f.write('tamper\n')
    with pytest.raises(ValueError,match='hash mismatch'):
        verify(ROOT,out)
