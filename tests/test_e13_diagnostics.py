"""Synthetic diagnostic fixture only; not a measured empirical result."""
import pytest
from sensorplacement.e13_diagnostics import analyze_summary_row


def fixture():
    return {'topology':'Aarnet','method':'GA_reference','flows':'200',
            'observed_visible_flows':'179','attack_visible_flows':'87',
            'true_positives':'1','false_positives':'6',
            'true_negatives':'94','false_negatives':'99',
            'attack_recall_end_to_end':'.01',
            'precision':str(1/7),'f1':str(2/107),'false_positive_rate':'.06'}


def test_detection_and_sensor_misses_separated():
    r=analyze_summary_row(fixture())
    assert r['visible_flow_fraction']==179/200
    assert r['missed_no_sensor_observation']==13
    assert r['missed_observed_but_not_alerted']==86
    assert r['missed_no_sensor_observation']+r['missed_observed_but_not_alerted']==99
    assert r['interpretation']=='VERY_LOW_RECALL'
    assert r['f1']==pytest.approx(2/107)


def test_cannot_claim_alert_without_sensor_visit():
    r=fixture();r['attack_visible_flows']='0'
    with pytest.raises(ValueError,match='incompatible'):
        analyze_summary_row(r)


def test_invalid_saved_recall_is_rejected():
    r=fixture();r['attack_recall_end_to_end']='.90'
    with pytest.raises(ValueError,match='inconsistent'):
        analyze_summary_row(r)


def test_confusion_matrix_must_match_flow_count():
    r=fixture();r['flows']='201'
    with pytest.raises(ValueError,match='inconsistent'):
        analyze_summary_row(r)
