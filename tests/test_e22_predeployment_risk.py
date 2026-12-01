"""E22: nonleaky risk scoring and independent post-event comparisons."""
from __future__ import annotations
import math,sys
from pathlib import Path
import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.risk_placement import risk_metrics,exact_risk_optimum,greedy_risk,random_risk
from sensorplacement.ga import genetic_algorithm,GAConfig
from sensorplacement.bpso import binary_pso,BPSOConfig
from run_e22_predeployment_risk import scenario_groups,execute
from sensorplacement.topology import load_topology,lookup_nodes
from run_e07_larger_topologies import SCENARIOS


def toy():
    graph=nx.cycle_graph(8)
    graph=nx.relabel_nodes(graph,{n:str(n) for n in graph})
    return build_scenario(graph,('0',),('4',),2,4)


def test_lower_tail_coverage_and_valid_score():
    s=toy();sel=s.eligible[:2]
    m=risk_metrics([s,s,s,s],sel)
    assert math.isclose(m.mean_coverage,coverage(s,sel),abs_tol=1e-10)
    assert math.isclose(m.lower_tail_coverage,coverage(s,sel),abs_tol=1e-10)
    assert math.isclose(m.objective,coverage(s,sel),abs_tol=1e-10)
    with pytest.raises(ValueError):risk_metrics([],sel)
    with pytest.raises(ValueError):risk_metrics([s],sel,tail_fraction=0)
    with pytest.raises(ValueError):risk_metrics([s],sel,tail_weight=2)


def test_exact_risk_oracle_and_greedy_feasibility():
    s=toy();cases=[s,s]
    sensors,metrics,count=exact_risk_optimum(cases)
    assert count==math.comb(len(s.eligible),2)
    assert math.isclose(metrics.objective,coverage(s,sensors))
    other,greedy,evals=greedy_risk(cases)
    assert len(other)==2 and greedy.objective<=metrics.objective+1e-12
    assert evals==2*len(s.eligible)-1
    with pytest.raises(ValueError):exact_risk_optimum(cases,max_combinations=1)


def test_default_optimiser_unchanged_and_custom_score_reproducible():
    s=toy();f=lambda sel:risk_metrics([s,s],sel).objective
    gc=GAConfig(population_size=8,evaluation_budget=24)
    bc=BPSOConfig(swarm_size=8,evaluation_budget=24)
    original_ga=genetic_algorithm(s,seed=20,config=gc).result
    custom_ga=genetic_algorithm(s,seed=20,config=gc,scorer=f).result
    assert original_ga.sensors==custom_ga.sensors
    assert original_ga.evaluations==24==custom_ga.evaluations
    original_bpso=binary_pso(s,seed=20,config=bc).result
    custom_bpso=binary_pso(s,seed=20,config=bc,scorer=f).result
    assert original_bpso.sensors==custom_bpso.sensors
    assert original_bpso.evaluations==24==custom_bpso.evaluations


def test_scenario_split_is_disjoint_and_test_not_used_in_training():
    source=ROOT/'data/topologies/Aarnet_derived.json'
    graph,_=load_topology(source);spec=SCENARIOS['Aarnet']
    base=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                         lookup_nodes(graph,spec['targets']),spec['k'],12)
    train,test=scenario_groups(graph,base,paths_per_pair=12,event_seed=72200)
    assert len(train)==6 and len(test)==8
    assert not (set(x[0] for x in train)&set(x[0] for x in test))
    assert train[0][0]=='nominal'
    assert all(e[0].startswith('e20_high_usage') or e[0].startswith('e21_bridge')
               for e in train[1:])
    assert all(e[2].eligible==base.eligible for e in train+test)
    assert any(sum(p.weight for p in sc.paths)<.999 for _,_,sc in test)


def test_runner_smoke_and_budget_accounting(tmp_path):
    out=execute(['--topologies','Aarnet','--runs','2','--evaluations','20',
                 '--population-size','10','--bootstrap','100',
                 '--output-root',str(tmp_path)])
    import csv,json
    rows=list(csv.DictReader((out/'runs.csv').open()))
    assert len(rows)==14
    for row in rows:
        candidate=int(row['objective_candidate_evaluations'])
        raw=int(row['optimisation_scenario_coverage_calls'])
        if row['method'].endswith('_risk'):
            assert raw==candidate*6
        else:
            assert raw==candidate
        if row['method'].endswith('_costmatched'):
            assert candidate==120
        else:assert candidate==20
    manifest=json.loads((out/'manifest.json').read_text())
    assert manifest['run_count']==14 and manifest['train_scenarios_per_topology']==6
    assert len(list(csv.DictReader((out/'event_catalogue.csv').open())))==14
