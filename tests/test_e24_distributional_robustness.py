"""E24 mathematical and procedural checks independent of experimental outputs."""
from __future__ import annotations
import math,random,sys
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from sensorplacement.distributional_robustness import worst_case_l1
from scipy.optimize import linprog


def lp_reference(values,p,radius):
    n=len(p)
    # Variables q_0..q_n, t_0..t_n, t >= |q-p| and sum t <= radius
    A=[];b=[]
    for j in range(n):
        row=[0.0]*(2*n);row[j]=1;row[n+j]=-1;A.append(row);b.append(p[j])
        row=[0.0]*(2*n);row[j]=-1;row[n+j]=-1;A.append(row);b.append(-p[j])
    A.append([0.0]*n+[1.0]*n);b.append(radius)
    sol=linprog(list(values)+[0.0]*n,A_ub=A,b_ub=b,A_eq=[[1.0]*n+[0.0]*n],b_eq=[1],bounds=[(0,None)]*(2*n),method='highs')
    assert sol.success,sol.message
    return sol.fun


def test_endpoints_and_monotonicity():
    v=(.2,.5,.9);p=(.25,.5,.25)
    values=[]
    for r in (0,.1,.5,1,1.5,2):
        value,q=worst_case_l1(v,p,r)
        assert abs(sum(q)-1)<1e-10
        assert sum(abs(x-y) for x,y in zip(q,p))<=r+1e-9
        values.append(value)
    assert values[0]==pytest.approx(sum(x*y for x,y in zip(v,p)))
    assert values[-1]==pytest.approx(min(v))
    assert values==sorted(values,reverse=True)


def test_analytic_matches_independent_linear_programming_oracle():
    rng=random.Random(20241119)
    for n in (2,3,4,6):
        for _ in range(25):
            v=[rng.random() for _ in range(n)]
            raw=[rng.random() for _ in range(n)];p=[x/sum(raw) for x in raw]
            radius=rng.uniform(0,2)
            ours,_=worst_case_l1(v,p,radius)
            assert ours==pytest.approx(lp_reference(v,p,radius),abs=1e-8)


@pytest.mark.parametrize('values,weights,radius', [((.1,.2),(-1,2),.2),((.1,),(.1,.9),.2),((.1,.2),(.5,.5),-1),((.1,.2),(.5,.5),2.1),((math.nan,.4),(.5,.5),.5)])
def test_invalid_inputs(values,weights,radius):
    with pytest.raises(ValueError):worst_case_l1(values,weights,radius)


def test_repeatable_and_budget_correct_with_project_scenario(tmp_path):
    from run_e07_larger_topologies import SCENARIOS
    from sensorplacement.topology import load_topology,lookup_nodes
    from sensorplacement.scenario import build_scenario
    from run_e22_predeployment_risk import scenario_groups
    from sensorplacement.minimax_risk import scenario_weights
    from run_e24_distributionally_robust import search
    graph,_=load_topology(ROOT/'data/topologies/Aarnet_derived.json')
    spec=SCENARIOS['Aarnet']
    base=build_scenario(graph,lookup_nodes(graph,spec['entries']),lookup_nodes(graph,spec['targets']),spec['k'],2)
    tg,_=scenario_groups(graph,base,paths_per_pair=2,event_seed=72200)
    cases=tuple(t[2] for t in tg)
    weights={r:scenario_weights(tg,r,split='train') for r in ('uniform','bridge_focus')}
    for method in ('GA_uniform_r10','BPSO_uniform_r10','random_uniform_r10','GA_nominal_costmatched'):
        first=search(base,cases,weights,method,seed=77,budget=20,population=5)
        second=search(base,cases,weights,method,seed=77,budget=20,population=5)
        assert first==second
        assert first[-1]==120
        assert first[1]==(120 if method.endswith('costmatched') else 20)


def test_smoke_outputs_pass_independent_audit(tmp_path):
    from run_e24_distributionally_robust import execute
    from run_e24_evidence_check import audit
    path=tmp_path/'e24'
    execute(['--topologies','Aarnet','--runs','2','--evaluations','20','--population-size','5',
             '--paths-per-pair','2','--bootstrap','100','--output-root',str(path)])
    assert audit(path)['status']=='PASS'
    with (path/'runs.csv').open('a',encoding='utf8') as f:f.write('corrupted\n')
    with pytest.raises(AssertionError,match='Hash mismatch'):audit(path)
