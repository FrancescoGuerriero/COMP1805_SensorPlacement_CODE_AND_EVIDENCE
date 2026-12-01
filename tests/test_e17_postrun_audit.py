"""Synthetic E17 checks. These are not measurements on CIC-IDS2017."""
from __future__ import annotations
import sys
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from sensorplacement.e17_audit import metrics_from_counts,summarise_overlay,paired_attack_intervals,aggregate_confusions


def test_confusions_reconstruct_precision_and_rates():
    m=metrics_from_counts(dict(true_positives=3,false_positives=1,true_negatives=5,false_negatives=2))
    assert m['observations']==11
    assert m['attack_recall']==pytest.approx(.6)
    assert m['precision']==pytest.approx(.75)
    assert m['false_positive_rate']==pytest.approx(1/6)
    assert m['attack_prevalence']==pytest.approx(5/11)
    agg=aggregate_confusions([dict(true_positives=1,false_positives=1,true_negatives=1,false_negatives=1),
         dict(true_positives=2,false_positives=0,true_negatives=4,false_negatives=1)])
    assert agg['true_positives']==3 and agg['observations']==11


def synthetic_relay():
    rows=[]
    for method in ('GA_reference','BPSO_reference','random_search','greedy'):
        for flow in range(30):
            attack=flow<15
            visible=flow%7!=0
            alert=visible and attack and (flow%4!=0 if method!='random_search' else flow%5==0)
            rows.append(dict(method=method,flow_id=flow,truth_attack=int(attack),
                visible=int(visible),alert=int(alert)))
    return rows


def test_overlay_summaries_reconcile_without_model_labels():
    rows=synthetic_relay()
    stats,truth=summarise_overlay(rows)
    assert len(stats)==4 and len(truth)==30
    for r in stats:
        assert r['observations']==30 and r['attack_flows']==15
        assert (r['true_positives']+r['attacks_missed_route']+
                r['attacks_missed_detector'])==15
        assert r['recall_given_visibility']<=1


def test_paired_bootstrap_has_fixed_seed_and_shared_flows():
    rows=synthetic_relay()
    a=paired_attack_intervals(rows,repeats=300,seed=9)
    b=paired_attack_intervals(rows,repeats=300,seed=9)
    assert a==b
    assert a['attack_flows']==15
    assert a['bootstrap_low_pp']<=a['recall_difference_pp']<=a['bootstrap_high_pp']
    broken=[r.copy() for r in rows if not (r['method']=='random_search' and r['flow_id']==2)]
    with pytest.raises(ValueError,match='same flow IDs'):
        paired_attack_intervals(broken,repeats=100)


def test_rejects_duplicated_or_impossible_receipts():
    rows=synthetic_relay()
    with pytest.raises(ValueError,match='Duplicated'):
        summarise_overlay(rows+[rows[0]])
    modified=[r.copy() for r in rows]
    modified[0]['visible']=0;modified[0]['alert']=1
    with pytest.raises(ValueError,match='Cannot alert'):
        summarise_overlay(modified)


def test_missing_e16_data_cannot_claim_postrun_pass(tmp_path):
    sys.path.insert(0,str(ROOT/'scripts'))
    from run_e17_postrun_audit import run
    with pytest.raises(ValueError,match='fully verified'):
        run(tmp_path,tmp_path/'out')
    assert not (tmp_path/'out/manifest.json').exists()
