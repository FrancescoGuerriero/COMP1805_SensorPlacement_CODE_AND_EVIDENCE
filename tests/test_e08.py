"""E08 regression checks for controlled parameter-sensitivity experiments."""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'scripts'))

from sensorplacement.topology import load_topology, lookup_nodes
from sensorplacement.scenario import build_scenario
from sensorplacement.bpso import binary_pso
from sensorplacement.ga import genetic_algorithm
from run_e07_larger_topologies import SCENARIOS
from run_e08_parameter_sensitivity import (
    make_settings, _mean_delta_by_seed, _verify_e07_reference, run
)


def test_factor_matrix_has_eighteen_levels_plus_dual_population():
    settings=make_settings(34, 100)
    assert len(settings)==21
    assert {x.group for x in settings}=={'E08-A','E08-B','E08-C','E08-D','E08-E','E08-F'}
    assert {x.group:sum(s.group==x.group for s in settings) for x in settings}=={
        'E08-A':3,'E08-B':3,'E08-C':3,'E08-D':3,'E08-E':3,'E08-F':6}
    assert len(set(x.config_id for x in settings))==16
    assert {s.config_id for s in settings if s.reference}=={'GA_reference','BPSO_reference'}
    for x in settings: x.config.validate()


def test_mutation_rate_scales_with_eligible_count():
    for m in (13,34,55):
        mut=[s for s in make_settings(m) if s.group=='E08-D']
        assert [s.config.mutation_rate for s in mut]==[.5/m,1/m,2/m]
        assert all(s.config.population_size==20 for s in mut)


def test_equal_budget_and_reproducible_on_both_methods():
    graph,_=load_topology(ROOT/'data'/'topologies'/'Aarnet_derived.json')
    spec=SCENARIOS['Aarnet']
    scenario=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                            lookup_nodes(graph,spec['targets']),spec['k'],8)
    settings=make_settings(len(scenario.eligible),40)
    for algorithm,fn in [('GA',genetic_algorithm),('BPSO',binary_pso)]:
        cfg=next(s.config for s in settings if s.algorithm==algorithm and s.reference)
        a=fn(scenario,seed=1805,config=cfg)
        b=fn(scenario,seed=1805,config=cfg)
        assert a.result.sensors==b.result.sensors
        assert a.result.weighted_coverage==b.result.weighted_coverage
        assert a.result.evaluations==b.result.evaluations==40
        assert len(a.history)==40
        assert len(a.result.sensors)==spec['k']
        assert set(a.result.sensors)<=set(scenario.eligible)


def test_reference_is_also_identical_to_E07_original():
    graph,_=load_topology(ROOT/'data'/'topologies'/'Aarnet_derived.json')
    spec=SCENARIOS['Aarnet']
    scenario=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                            lookup_nodes(graph,spec['targets']),spec['k'],8)
    settings=make_settings(len(scenario.eligible),100)
    old={}
    with (ROOT/'results'/'E07_larger_topologies'/'runs_all.csv').open(newline='') as f:
        for r in csv.DictReader(f):
            if r['topology']=='Aarnet' and r['seed']=='1805':
                old[r['algorithm']]=float(r['coverage'])
    for algo,fn in [('GA',genetic_algorithm),('BPSO',binary_pso)]:
        cfg=next(s.config for s in settings if s.algorithm==algo and s.reference)
        result=fn(scenario,seed=1805,config=cfg).result
        assert math.isclose(result.weighted_coverage,old[algo],abs_tol=1e-12)


def test_paired_differences_are_percentage_points():
    rows=[{'seed':1,'coverage':.7},{'seed':2,'coverage':.8}]
    base=[{'seed':1,'coverage':.6},{'seed':2,'coverage':.7}]
    d=_mean_delta_by_seed(rows,base)
    assert d['mean_delta_pp_vs_reference']==pytest.approx(10)
    assert d['paired_delta_sd_pp']==pytest.approx(0)
    with pytest.raises(ValueError):
        _mean_delta_by_seed(rows,base[:1])


def test_cli_rejects_budget_less_than_40(tmp_path):
    with pytest.raises(ValueError):
        run(['--runs','2','--evaluations','39',
             '--output-root',str(tmp_path)])


def test_smoke_run_writes_one_unique_run_per_config_and_seed(tmp_path):
    result=run(['--topologies','Aarnet','--runs','2','--evaluations','40',
                '--output-root',str(tmp_path)])
    manifest=result['manifest']
    assert len(result['runs'])==16*2
    assert manifest['total_fitness_calls']==16*2*40
    assert manifest['e07_reference_cross_check']['performed'] is False
    assert len(result['summary'])==21
    assert all(row['evaluation_budget']==40 for row in result['summary'])
    assert all(row['evaluations']==40 for row in result['runs'])
    assert len({(r['algorithm'],r['config_id'],r['seed']) for r in result['runs']})==32
    assert (tmp_path/'runs.csv').exists()
    assert (tmp_path/'summary.csv').exists()
    assert (tmp_path/'manifest.json').exists()
    for factor in 'ABCDEF':
        assert (tmp_path/f'E08-{factor}_sensitivity.png').exists()
    assert (tmp_path/'relative_changes.png').exists()
