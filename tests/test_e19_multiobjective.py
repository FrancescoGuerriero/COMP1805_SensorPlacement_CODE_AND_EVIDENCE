"""Tests for E19 multi-objective placement and exact reference properties."""
from __future__ import annotations

import csv
import json
import sys
from dataclasses import replace
from pathlib import Path

import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.multiobjective import (ParetoEvaluator, ParetoPoint,
    dominates, equivalent, pareto_add, clean_front, nsga2, pareto_random_search,
    exhaustive_pareto,hypervolume,front_coverage,verify_against_original)
from run_e19_multiobjective_placement import execute,paired_bootstrap


def tiny():
    g=nx.cycle_graph(7)
    g=nx.relabel_nodes(g,lambda n:str(n))
    return build_scenario(g,['0'],['3'],sensor_budget=3,max_paths_per_pair=4)


def test_mask_scoring_matches_canonical_coverage_and_failure():
    s=tiny(); e=ParetoEvaluator(s,3)
    for names in ((s.eligible[0],),s.eligible[:2],s.eligible[:3]):
        p=e.assess(names)
        verify_against_original(s,p)
        assert p.nominal==pytest.approx(coverage(s,names))
        assert p.worst_failure <= p.nominal
    assert e.evaluations==3 and e.coverage_subcalculations==9


def test_domination_and_cost_directions():
    a=ParetoPoint(('1','2'),.8,.6,2)
    b=ParetoPoint(('1','3'),.7,.5,2)
    c=ParetoPoint(('1',),.8,0,1)
    assert dominates(a,b) and not dominates(b,a)
    assert not dominates(a,c) and not dominates(c,a)
    front=clean_front([a,b,c])
    assert len(front)==2


def test_equal_objective_deduplication_stable():
    f=[]
    assert pareto_add(f,ParetoPoint(('z',),.4,0,1))
    assert pareto_add(f,ParetoPoint(('a',),.4,0,1))
    assert len(f)==1 and f[0].sensors==('a',)


def test_exact_pareto_bounded_and_reproducible():
    s=tiny(); r=exhaustive_pareto(s,max_sensors=3)
    assert r.evaluations==sum(__import__('math').comb(len(s.eligible),k) for k in (1,2,3))
    assert all(not dominates(a,b) for a in r.front for b in r.front if a!=b)
    assert 0 <= hypervolume(r.front,3) <= 1
    assert r.front==exhaustive_pareto(s,max_sensors=3).front
    with pytest.raises(ValueError): exhaustive_pareto(s,max_sensors=3,max_combinations=1)


def test_nsga2_random_budget_determinism_and_oracle_bound():
    s=tiny(); exact=exhaustive_pareto(s,max_sensors=3)
    for algo in (nsga2,pareto_random_search):
        config={'population_size':10} if algo is nsga2 else {}
        r=algo(s,seed=42,max_sensors=3,evaluation_budget=65,**config)
        t=algo(s,seed=42,max_sensors=3,evaluation_budget=65,**config)
        assert r==t
        assert len(r.history)==65 and r.evaluations==65
        assert r.coverage_subcalculations>=130
        assert hypervolume(r.front,3)<=hypervolume(exact.front,3)+1e-10
        assert 0<=front_coverage(r.front,exact.front)<=1
        assert all(1 <= p.sensor_count <= 3 for p in r.front)


def test_invalid_inputs():
    s=tiny(); e=ParetoEvaluator(s,3)
    with pytest.raises(ValueError):e.assess_mask(0)
    with pytest.raises(ValueError):e.assess_mask((1<<len(s.eligible))-1)
    with pytest.raises(ValueError):e.assess(('unknown',))
    with pytest.raises(ValueError):nsga2(s,seed=1,population_size=3,evaluation_budget=10)
    with pytest.raises(ValueError):pareto_random_search(s,seed=1,evaluation_budget=0)
    with pytest.raises(ValueError):hypervolume([],0)


def test_hypervolume_exact_known_rectangles():
    # Sensor count 1 gives zero worst-failure coverage, thus no volume;
    # sensor count 2 yields 0.8 * 0.5 * 1/2 = 0.2 on kmax=2.
    point=ParetoPoint(('a','b'),0.8,0.5,2)
    assert hypervolume([point],2)==pytest.approx(.2)
    assert hypervolume([ParetoPoint(('a',),.9,0,1)],2)==0
    pts=[point,ParetoPoint(('a','c'),.6,.7,2)]
    # (0..0.6)*0.7 + (0.6..0.8)*0.5, multiplied by 0.5
    assert hypervolume(pts,2)==pytest.approx(.26)


def test_paired_bootstrap_tight_interval():
    ci=paired_bootstrap([.1]*8,seed=1,reps=200)
    assert ci['delta_mean']==pytest.approx(.1)
    assert ci['ci_low']==pytest.approx(.1)
    assert ci['ci_high']==pytest.approx(.1)


def test_e19_end_to_end_single_topology(tmp_path):
    out=tmp_path/'e19'
    manifest=execute(['--topologies','Aarnet','--runs','2','--budgets','30',
                      '--population-size','10','--max-sensors','2',
                      '--bootstrap','100','--output-root',str(out)])
    assert manifest['stochastic_runs']==4
    assert manifest['stochastic_candidate_evaluations']==120
    assert (out/'exact_pareto_fronts.png').stat().st_size>0
    with (out/'runs.csv').open(newline='') as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==4
    assert all(float(row['hypervolume_ratio'])<=1+1e-8 for row in rows)
    assert {r['algorithm'] for r in rows}=={'NSGA2','random_search'}
    assert (out/'manifest.json').exists()


def test_e19_actual_evidence_consistent():
    from run_e19_evidence_check import verify
    result=verify(ROOT)
    assert result['runs']==360
    assert result['candidate_evaluations']==90000


def test_e19_evidence_rejects_tampering(tmp_path):
    from run_e19_evidence_check import verify
    source=ROOT/'results/E19_multiobjective'
    dest=tmp_path/'results/E19_multiobjective'
    dest.mkdir(parents=True)
    import shutil
    for f in source.iterdir():
        if f.suffix in ('.csv','.json'):
            shutil.copy2(f,dest/f.name)
    with (dest/'runs.csv').open('a',encoding='utf8') as f:f.write('TAMPERED')
    with pytest.raises(ValueError,match='hash mismatch'):
        verify(ROOT,dest)
