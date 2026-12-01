"""E13 functionality tests with synthetic fixtures — NOT empirical IDS evidence."""
from __future__ import annotations
import asyncio
import csv
import importlib.util
from pathlib import Path

import networkx as nx
import pytest
from sensorplacement.overlay_observation import LocalTCPOverlay, ObservedHop, verified_visits
from sensorplacement.overlay_validation import check_e13

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location('e13_runner',ROOT/'scripts/run_e13_overlay_validation.py')
assert SPEC and SPEC.loader
import sys
sys.path.insert(0,str(ROOT/'scripts'))
module=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def test_real_localhost_tcp_hops_are_received():
    graph=nx.path_graph(['src','relay','target'])
    async def task():
        async with LocalTCPOverlay(graph) as net:
            await net.send(0,('src','relay','target'),{'SYN Flag Count':2.0})
            result=verified_visits(graph,{0:('src','relay','target')},net.hops,net.delivered_ids)
            assert result == {0:{'src','relay','target'}}
            assert [h.node for h in sorted(net.hops,key=lambda h:h.hop)] == ['src','relay','target']
            assert len({h.feature_sha256 for h in net.hops})==1
    asyncio.run(task())


def test_transport_rejects_labels_and_nonedge_routes():
    graph=nx.path_graph(['src','relay','target'])
    async def task():
        async with LocalTCPOverlay(graph) as net:
            with pytest.raises(ValueError,match='labels'):
                await net.send(0,('src','relay','target'),{'Label':1})
            with pytest.raises(ValueError,match='Route'):
                await net.send(1,('src','target'),{'Flow Duration':2.0})
    asyncio.run(task())


def test_missing_or_tampered_receipts_fail():
    g=nx.path_graph(['a','b','c'])
    hops=[ObservedHop(0,'a',0,60,'hash1'),ObservedHop(0,'c',2,60,'hash1')]
    with pytest.raises(ValueError,match='Incomplete'):
        verified_visits(g,{0:('a','b','c')},hops,{0})
    hops=[ObservedHop(0,'a',0,60,'hash1'),ObservedHop(0,'b',1,60,'hash2'),ObservedHop(0,'c',2,60,'hash1')]
    with pytest.raises(ValueError,match='changed'):
        verified_visits(g,{0:('a','b','c')},hops,{0})


def test_alert_requires_observed_sensor_node():
    traces=[{'truth_attack':True},{'truth_attack':False}]
    visits={0:{'entry','a','target'},1:{'entry','b','target'}}
    places={'GA_reference':('a',),'BPSO_reference':('b',)}
    summaries,flows,alerts=module.observation_metrics(traces,visits,places,{(0,'a'):True,(1,'b'):False},{(0,'a'):-.3,(1,'b'):.3})
    a=next(s for s in summaries if s['method']=='GA_reference')
    b=next(s for s in summaries if s['method']=='BPSO_reference')
    assert a['true_positives']==1 and a['false_negatives']==0
    assert b['true_positives']==0 and b['false_negatives']==1
    assert all(e['sensor_node'] in visits[e['flow_id']] for e in alerts)


def test_no_e13_record_does_not_clear_warning(tmp_path):
    # Avoid tests depending on whether this user has already generated E13 output.
    status,detail=check_e13(tmp_path)
    assert status=='WARN' and 'No E13' in detail


def test_e13_runner_three_topologies_synthetic_smoke(tmp_path):
    """Use fake training/evaluation feature CSVs only to test pipeline mechanics.

    Never copy these outputs into the project's results directory or call
    them genuine CIC-IDS2017 traffic evidence.
    """
    from run_e12_empirical_ids import FEATURES
    train=tmp_path/'Monday-WorkingHours.pcap_ISCX.csv'
    test=tmp_path/'Tuesday-WorkingHours.pcap_ISCX.csv'
    fields=list(FEATURES)+['Label']
    with train.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for i in range(500):
            w.writerow({**{k:float((i+j)%19) for j,k in enumerate(FEATURES)},'Label':'BENIGN'})
    with test.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for i in range(150):
            w.writerow({**{k:float((i+j)%19)+(40 if i%2 else 0) for j,k in enumerate(FEATURES)},
                        'Label':'FTP-Patator' if i%2 else 'BENIGN'})
    result=module.run(['--train-csv',str(train),'--eval-csv',str(test),
                       '--flows-per-class','25','--train-size','400',
                       '--chunk-size','100','--output-root',str(tmp_path/'results/E13_overlay_validation')])
    assert len(result['per_topology'])==3
    assert all(d['flows_delivered']==50 for d in result['per_topology'].values())
    # Create verification root with test inputs, topologies and E09 historical placements
    # without copying any resulting synthetic metrics into the deliverable archive.
    out=tmp_path/'results/E13_overlay_validation'
    assert all((out/name/'summary.csv').is_file() for name in ('Aarnet','Geant2012','Garr201201'))
    assert len(list(csv.DictReader((out/'Geant2012/hop_observations.csv').open())))>=50


def test_e13_evidence_verifier_checks_observed_real_tcp_receipts(tmp_path):
    """A fake CSV exercises evidence coherence; it does NOT confer provenance.

    Even a PASS from this mechanical checker is not a certificate that supplied
    data are official CIC-IDS2017 or that the overlay is a physical network.
    """
    import shutil
    from run_e12_empirical_ids import FEATURES
    train=tmp_path/'Monday-WorkingHours.pcap_ISCX.csv'
    evalfile=tmp_path/'Tuesday-WorkingHours.pcap_ISCX.csv'
    fields=list(FEATURES)+['Label']
    with train.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for i in range(500):
            w.writerow({**{k:float((i+j)%37) for j,k in enumerate(FEATURES)},'Label':'BENIGN'})
    with evalfile.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for i in range(240):
            w.writerow({**{k:float((i+j)%37)+(45 if i%2 else 0) for j,k in enumerate(FEATURES)},
                        'Label':'DoS' if i%2 else 'BENIGN'})
    topo=tmp_path/'data/topologies'
    topo.mkdir(parents=True)
    for name in ('Aarnet','Geant2012','Garr201201'):
        shutil.copy2(ROOT/'data/topologies'/f'{name}_derived.json',topo)
    module.run(['--train-csv',str(train),'--eval-csv',str(evalfile),
                '--flows-per-class','100','--train-size','400',
                '--chunk-size','100','--output-root',str(tmp_path/'results/E13_overlay_validation')])
    status,detail=check_e13(tmp_path)
    assert status=='PASS',detail
    assert 'NOT live provider-network' in detail
    # The post-run diagnostic must accept the same verified evidence and
    # provide all 12 comparisons without changing the E13 measurements.
    from run_e13_results_diagnostic import run as diagnose
    diagnostics=diagnose(tmp_path,tmp_path/'results/E13_interpretation/diagnostic_summary.csv')
    assert len(diagnostics)==12
    assert all(d['false_negatives']==(d['missed_no_sensor_observation']+d['missed_observed_but_not_alerted']) for d in diagnostics)
    # Forgeries/accidental modifications to trace exports must not validate.
    target=tmp_path/'results/E13_overlay_validation/Geant2012/hop_observations.csv'
    target.write_text(target.read_text()+'\n')
    status,detail=check_e13(tmp_path)
    assert status=='FAIL',detail
    assert 'modified' in detail
