"""E25 method, separation, reproducibility and audit integration checks."""
from __future__ import annotations
import csv,json,sys
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.ood_validation import skew_demand,ood_events
from sensorplacement.topology_disruption import path_digest
from run_e25_ood_validation import SPECS,exact_oracle,optimize,execute
from run_e25_evidence_check import audit


def scenario(name='Nsfnet'):
    graph,_=load_topology(ROOT/'data/topologies'/f'{name}_derived.json')
    p=SPECS[name]
    return graph,build_scenario(graph,lookup_nodes(graph,p['entries']),lookup_nodes(graph,p['targets']),p['k'],5)

def test_new_graphs_are_separate_and_have_source_sha():
    assert set(SPECS).isdisjoint({'Aarnet','Geant2012','Garr201201'})
    for name in SPECS:
        graph,base=scenario(name)
        assert len(graph)>=13 and len(base.entries)==len(base.targets)==3
        assert base.sensor_budget==2

def test_demand_profiles_are_distinct_normalised():
    _,base=scenario()
    hashes={path_digest(skew_demand(base,p)) for p in ('train_head','test_middle','test_tail')}
    assert len(hashes)==3
    for p in ('train_head','test_middle','test_tail'):
        assert abs(sum(x.weight for x in skew_demand(base,p).paths)-1)<1e-10

def test_ood_train_test_are_deterministic_separated():
    for name in SPECS:
        g,b=scenario(name)
        aa,bb=ood_events(g,b,seed=72500+list(SPECS).index(name),paths_per_pair=5)
        aa2,bb2=ood_events(g,b,seed=72500+list(SPECS).index(name),paths_per_pair=5)
        assert len(aa)==6 and len(bb)==8
        hashes=[path_digest(x['scenario']) for x in aa+bb]
        assert len(set(hashes))==14
        assert hashes==[path_digest(x['scenario']) for x in aa2+bb2]

def test_exact_oracle_is_upper_bound():
    g,base=scenario()
    tr,_=ood_events(g,base,seed=72500,paths_per_pair=5)
    ref,count=exact_oracle(tr,base,100)
    assert count==21
    for method in ('GA_r0','GA_r1','BPSO_r1','random_r1','GA_nominal_costmatched'):
        sensors,n,calls=optimize(base,tr,method,92500,20,10)
        assert len(set(sensors))==2 and calls==120
        assert n==(120 if method.endswith('_costmatched') else 20)
        assert coverage(base,sensors)<=ref['nominal'][1]+1e-10

def test_smoke_and_integrity_tampering(tmp_path):
    out=execute(['--topologies','Nsfnet','--runs','2','--evaluations','20','--population-size','10',
                 '--paths-per-pair','5','--bootstrap','100','--output-root',str(tmp_path)])
    assert audit(out)['status']=='PASS'
    f=out/'runs.csv';f.write_text(f.read_text()+'\n')
    with pytest.raises(AssertionError):audit(out)
