"""E15 constrained budget and post-selection stress accounting checks."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import networkx as nx
import pytest

ROOT=Path(__file__).resolve().parents[1]
S=importlib.util.spec_from_file_location('e15',ROOT/'scripts/run_e15_scenario_stress.py')
assert S and S.loader
m=importlib.util.module_from_spec(S);S.loader.exec_module(m)


def small_graph():
    g=nx.cycle_graph(9)
    g.add_edge(0,4);g.add_edge(2,7)
    return nx.relabel_nodes(g,{v:str(v) for v in g})


def test_exact_budget_and_postselection_stress():
    rows,refs=m.evaluate_case(small_graph(),('0',),('5',),'synthetic_graph',2,2,4,
                              91000,3,30,10,1000)
    assert len(rows)==9
    assert {r['algorithm'] for r in rows}=={'GA','BPSO','random_search'}
    assert all(r['evaluations']==30 and len(r['sensors'].split(';'))==2 for r in rows)
    assert all(0<=r['stress_coverage']<=1 for r in rows)
    assert {'oracle','greedy'}=={r['algorithm'] for r in refs}
    assert refs[0]['evaluations']!=30  # no false claim of an equal greedy budget
    optimum=next(r['coverage'] for r in refs if r['algorithm']=='oracle')
    assert all(r['coverage']<=optimum+1e-10 for r in rows)


def test_oracle_skip_is_reported_as_missing():
    rows,refs=m.evaluate_case(small_graph(),('0',),('5',),'synthetic_graph',2,2,4,
                              91000,2,20,10,1)
    assert {r['algorithm'] for r in refs}=={'greedy'}
    assert all(r['exact_hit']=='' for r in rows)


def test_cli_rejects_inconsistent_stress_path_cap(tmp_path):
    with pytest.raises(ValueError,match='Invalid'):
        m.run(['--topologies','Aarnet','--sensor-budgets','1','--path-caps','8',
               '--stress-path-cap','4','--output-root',str(tmp_path)])
