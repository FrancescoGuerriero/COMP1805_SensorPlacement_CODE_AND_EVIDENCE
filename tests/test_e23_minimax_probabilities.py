"""E23 methodological/regression tests, including future-output smoke validation."""
import math,sys,json,csv
from pathlib import Path
import pytest
import networkx as nx
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.minimax_risk import normalized_weights,score_vector,scenario_weights,evaluate
from run_e23_minimax_probabilities import execute,oracle
from run_e23_evidence_check import audit
from run_e22_predeployment_risk import scenario_groups
from run_e07_larger_topologies import SCENARIOS
from sensorplacement.topology import load_topology,lookup_nodes


def toy():
    graph=nx.relabel_nodes(nx.cycle_graph(7),lambda n:str(n))
    return build_scenario(graph,('0',),('3',),2,4)


def test_weights_reject_nans_negatives_zero_and_empty():
    for vals in [[],[0,0],[-1,2],[1,float('nan')],[1,float('inf')]]:
        with pytest.raises(ValueError):normalized_weights(vals)
    assert sum(normalized_weights([2,4,4]))==pytest.approx(1)


def test_minimax_and_weighted_mean_have_distinct_sensible_scores():
    vals=(.1,.4,.8)
    a=score_vector(vals,[1,1,1]);b=score_vector(vals,[1,1,8])
    assert a.minimum==b.minimum==.1
    assert a.weighted==pytest.approx(sum(vals)/3)
    assert b.weighted>a.weighted
    assert a.values==vals
    with pytest.raises(ValueError):score_vector(vals,[1,1])
    with pytest.raises(ValueError):score_vector([1.5,0],[1,1])


def test_weights_predeclared_independent_of_sensor_choices():
    graph,_=load_topology(ROOT/'data/topologies/Aarnet_derived.json');spec=SCENARIOS['Aarnet']
    s=build_scenario(graph,lookup_nodes(graph,spec['entries']),lookup_nodes(graph,spec['targets']),spec['k'],12)
    train,hold=scenario_groups(graph,s,paths_per_pair=12,event_seed=72200)
    assert len(train)==6 and len(hold)==8
    uniform=scenario_weights(train,'uniform',split='train')
    bridge=scenario_weights(train,'bridge_focus',split='train')
    usage=scenario_weights(train,'high_usage_focus',split='train')
    assert len(set(bridge))>1 and len(set(usage))>1
    assert bridge!=uniform!=usage
    route=scenario_weights(hold,'route_focus',split='holdout')
    part=scenario_weights(hold,'partition_focus',split='holdout')
    assert len(set(route))>1 and len(set(part))>1
    assert sum(route)==pytest.approx(1)
    assert tuple(route)==scenario_weights(hold,'route_focus',split='holdout')
    with pytest.raises(ValueError):scenario_weights(train,'route_focus',split='train')


def test_oracle_bound_and_placement_feasibility():
    s=toy();w={'uniform':(1/2,1/2),'nominal_focus':(.8,.2),
               'bridge_focus':(.2,.8),'high_usage_focus':(.5,.5)}
    exact,count=oracle((s,s),w,{},limit=100)
    assert count==math.comb(len(s.eligible),2)
    assert exact['maximin'][1]==pytest.approx(exact['weighted_uniform'][1])
    assert exact['maximin'][1]==pytest.approx(coverage(s,exact['maximin'][0]))
    with pytest.raises(ValueError):oracle((s,s),w,{},limit=1)


def test_smoke_runner_and_independent_audit(tmp_path):
    target=execute(['--topologies','Aarnet','--runs','2','--evaluations','20',
                    '--population-size','10','--bootstrap','100','--output-root',str(tmp_path)])
    report=audit(target)
    assert report['status']=='PASS' and report['runs']==16
    rows=list(csv.DictReader((target/'runs.csv').open()))
    assert all(int(r['scenario_coverage_calls'])==120 for r in rows)
    assert sum(int(r['candidate_evaluations'])==120 for r in rows)==2
    assert len(list(csv.DictReader((target/'summary.csv').open())))==32
    with open(target/'manifest.json') as f:meta=json.load(f)
    assert meta['physical_network_measurements'] is False


def test_tampered_run_fails_evidence_check(tmp_path):
    target=execute(['--topologies','Aarnet','--runs','2','--evaluations','20',
                    '--population-size','10','--bootstrap','100','--output-root',str(tmp_path)])
    with open(target/'runs.csv','a') as f:f.write('tampered\n')
    with pytest.raises(AssertionError,match='Hash mismatch'):
        audit(target)
