"""E09 independent seed and robustness regression tests."""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
sys.path.insert(0,str(ROOT/"scripts"))

from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.robustness import failure_profile,exhaustive_robust_optimum
from sensorplacement.baselines import exhaustive_optimum
from run_e07_larger_topologies import SCENARIOS
from run_e09_seed_robustness import _configurations,_paired_comparison,run


def _scenario():
    graph,_=load_topology(ROOT/"data"/"topologies"/"Aarnet_derived.json")
    spec=SCENARIOS["Aarnet"]
    return build_scenario(graph,lookup_nodes(graph,spec["entries"]),
                          lookup_nodes(graph,spec["targets"]),spec["k"],8)


def test_failure_profile_is_monotone_and_full_sensor_deployment():
    s=_scenario()
    choice=tuple(s.eligible[:s.sensor_budget])
    prof=failure_profile(s,choice)
    assert prof.nominal_coverage==pytest.approx(coverage(s,choice))
    assert 0 <= prof.worst_failure_coverage <= prof.mean_failure_coverage <= prof.nominal_coverage+1e-12
    assert len(prof.after_failure)==s.sensor_budget
    for failed, val in prof.after_failure:
        assert val==pytest.approx(coverage(s,tuple(x for x in choice if x!=failed)))
    with pytest.raises(ValueError):
        failure_profile(s,choice[:1])
    with pytest.raises(ValueError):
        failure_profile(s,(choice[0],)*s.sensor_budget)


def test_robust_oracle_is_at_least_any_candidate_under_single_failure():
    s=_scenario()
    robust=exhaustive_robust_optimum(s)
    nominal=exhaustive_optimum(s)
    assert robust.placements_examined==math.comb(len(s.eligible),s.sensor_budget)
    assert robust.coverage_calls==robust.placements_examined*(s.sensor_budget+1)
    assert robust.worst_failure_coverage >= failure_profile(s,nominal.sensors).worst_failure_coverage-1e-12
    assert robust.nominal_coverage <= nominal.weighted_coverage+1e-12


def test_e08_selected_configuration_plan_is_frozen():
    aa=_configurations("Aarnet",100)
    ge=_configurations("Geant2012",100)
    ga=_configurations("Garr201201",100)
    assert all(x["GA_crossover095"].crossover_rate==.95 for x in (aa,ge,ga))
    assert "BPSO_swarm40" not in aa and "BPSO_swarm40" not in ge
    assert ga["BPSO_swarm40"].swarm_size==40
    assert all(x["GA_reference"].crossover_rate==.8 for x in (aa,ge,ga))


def test_paired_bootstrap_is_reproducible():
    a=[{"seed":81805,"coverage":.7},{"seed":81806,"coverage":.8}]
    b=[{"seed":81805,"coverage":.6},{"seed":81806,"coverage":.7}]
    x=_paired_comparison(a,b,"coverage",1,200)
    assert x==_paired_comparison(a,b,"coverage",1,200)
    assert x["mean_delta_pp"]==pytest.approx(10)
    with pytest.raises(ValueError):
        _paired_comparison(a,b[:1],"coverage",1,200)


def test_holdout_seed_overlap_rejected(tmp_path):
    with pytest.raises(ValueError,match="overlap"):
        run(["--runs","2","--seed","1834","--topologies","Aarnet",
             "--output-root",str(tmp_path)])


def test_e09_small_smoke_output_and_exact_budget(tmp_path):
    result=run(["--runs","2","--seed","81805","--topologies","Aarnet",
                "--evaluations","40","--bootstrap-replicates","100",
                "--output-root",str(tmp_path)])
    assert len(result["runs"])==8
    assert result["manifest"]["fitness_calls_stochastic"]==8*40
    assert set(r["method"] for r in result["runs"])=={
        "GA_reference","GA_crossover095","BPSO_reference","random_search"}
    assert all(r["evaluations"]==40 for r in result["runs"])
    assert all(0 <= r["worst_failure_coverage"] <= r["coverage"]+1e-12 for r in result["runs"])
    assert (tmp_path/"manifest.json").exists()
    assert (tmp_path/"summary.csv").exists()
    assert (tmp_path/"failure_events.csv").exists()
    assert len(list(csv.DictReader((tmp_path/"failure_events.csv").open())))==8*3
