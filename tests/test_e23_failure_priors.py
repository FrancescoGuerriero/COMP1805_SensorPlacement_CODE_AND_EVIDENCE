"""E23: unit, integration, leakage and recorded-budget tests."""
from __future__ import annotations
import csv,json,math,sys
from pathlib import Path
import networkx as nx
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from sensorplacement.scenario import build_scenario
from sensorplacement.failure_priors import Case,prior_weights,metric_from_values,objective,exact_optimum,random_optimum
from sensorplacement.topology import load_topology,lookup_nodes
from run_e07_larger_topologies import SCENARIOS
from run_e23_failure_probability_sensitivity import balanced_split,execute,choose
from run_e23_evidence_check import audit


def toy():
    g=nx.relabel_nodes(nx.cycle_graph(8),{i:str(i) for i in range(8)})
    s=build_scenario(g,('0',),('4',),2,4)
    return (Case('nominal','nominal',s),Case('route_shift','route',s),Case('bridge','bridge',s))


def test_prior_normalization_and_monotonic_shift():
    cases=toy()
    assert all(math.isclose(sum(prior_weights(cases,p)),1.) for p in ('uniform','partition_heavy','route_heavy'))
    assert prior_weights(cases,'route_heavy')[1]>prior_weights(cases,'uniform')[1]
    assert prior_weights(cases,'partition_heavy')[2]>prior_weights(cases,'uniform')[2]
    with pytest.raises(ValueError):prior_weights(cases,'observed_probabilities')


def test_metric_worst_case_and_exact():
    cases=toy();vals=(.7,.9,.2)
    assert math.isclose(metric_from_values(vals,[1/3]*3,'expected'),.6)
    assert math.isclose(metric_from_values(vals,[1/3]*3,'minimax'),.2)
    assert math.isclose(metric_from_values(vals,[1/3]*3,'hybrid'),.65*.6+.35*.2)
    winner,val,count=exact_optimum(cases,'minimax')
    assert count==math.comb(len(cases[0].scenario.eligible),2)
    assert math.isclose(val,objective(cases,winner,'minimax'))
    with pytest.raises(ValueError):exact_optimum(cases,'minimax',max_combinations=1)
    with pytest.raises(ValueError):metric_from_values([.5,.4],[.5],'expected')


def test_no_use_of_unseen_disruptions_in_scorer():
    path=ROOT/'data/topologies/Aarnet_derived.json';g,_=load_topology(path);spec=SCENARIOS['Aarnet']
    s=build_scenario(g,lookup_nodes(g,spec['entries']),lookup_nodes(g,spec['targets']),spec['k'],12)
    train,holdout=balanced_split(g,s,paths_per_pair=12,event_seed=72200)
    assert len(train)==8 and len(holdout)==6
    assert len({c.event_id for c in train+holdout})==14
    assert {c.category for c in train}>={'nominal','bridge','route','double','high_usage','uniform_link'}
    assert any(c.category=='triple' for c in holdout) and not any(c.category=='triple' for c in train)
    x=choose(s,train,'GA_minimax',seed=77,budget=24,population=8)
    assert x[1:]==(24,objective(train,x[0],'minimax'),8)
    assert len(x[0])==s.sensor_budget


def test_seed_reproducibility_and_random_control():
    cases=toy()
    a=random_optimum(cases,'expected','route_heavy',seed=100,evaluations=16)
    b=random_optimum(cases,'expected','route_heavy',seed=100,evaluations=16)
    assert a==b


def test_smoke_runner_and_evidence_audit(tmp_path):
    out=execute(['--topologies','Aarnet','--runs','2','--evaluations','20',
                 '--population-size','10','--bootstrap','100','--output-root',str(tmp_path)])
    rows=list(csv.DictReader((out/'runs.csv').open()))
    assert len(rows)==32
    meta=json.loads((out/'manifest.json').read_text())
    assert meta['training_scenarios']==8 and meta['holdout_scenarios']==6
    for r in rows:
        calls=int(r['candidate_fitness_calls']);scenario_calls=int(r['optimisation_scenario_calls'])
        if r['method'].endswith('_costmatched'):
            assert calls==160 and scenario_calls==160
        elif r['method'].endswith('_nominal'):
            assert calls==20 and scenario_calls==20
        else:
            assert calls==20 and scenario_calls==160
    assert audit(output_root=out)['status']=='PASS'
    with (out/'runs.csv').open('a') as f:f.write('\nmodified\n')
    with pytest.raises(AssertionError,match='Altered evidence'):
        audit(output_root=out)


def test_scenario_event_category_validation():
    cases=toy()
    with pytest.raises(ValueError):prior_weights((cases[0],Case('bad','unknown',cases[0].scenario)),'uniform')
    with pytest.raises(ValueError):prior_weights([cases[0],cases[0]],'uniform')
