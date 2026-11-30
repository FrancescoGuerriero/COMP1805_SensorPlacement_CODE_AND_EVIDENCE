"""Pure post-run metrics for E13: distinguish coverage from detection.

These are *emulated* sensor-observation metrics, never real provider-network IDS
measurements. Input rows must first pass the E13 evidence verifier.
"""
from __future__ import annotations
from math import isclose


def analyze_summary_row(r: dict[str, str]) -> dict[str, object]:
    """Return transparent confusion matrix and failure-cause decomposition.

    Attacks not observed by any selected virtual sensor are distinct from
    attacks observed but not classified as anomalous. No labels or placements
    are changed, and no detector tuning uses the Tuesday test labels.
    """
    int_fields=('flows','observed_visible_flows','attack_visible_flows',
                'true_positives','false_positives','true_negatives','false_negatives')
    v={k:int(r[k]) for k in int_fields}
    if min(v.values())<0 or v['flows']!=sum(v[k] for k in (
            'true_positives','false_positives','true_negatives','false_negatives')):
        raise ValueError('E13 confusion matrix is internally inconsistent')
    positives=v['true_positives']+v['false_negatives']
    negatives=v['true_negatives']+v['false_positives']
    vis_attack=v['attack_visible_flows']
    vis_all=v['observed_visible_flows']
    if (not positives or not negatives or
        vis_attack>positives or vis_all>v['flows'] or vis_attack>vis_all or
        vis_all-vis_attack>negatives or
        v['true_positives']>vis_attack or
        v['false_positives']>vis_all-vis_attack):
        raise ValueError('E13 observed sensor events incompatible with confusion matrix')
    missed_due_to_route=positives-vis_attack
    missed_at_detector=vis_attack-v['true_positives']
    if missed_due_to_route+missed_at_detector!=v['false_negatives']:
        raise ValueError('False-negative decomposition is inconsistent')
    def div(a,b): return a/b if b else 0.
    tp=v['true_positives'];fp=v['false_positives'];fn=v['false_negatives']
    recall=div(tp,positives)
    precision=div(tp,tp+fp)
    f1=div(2*tp,2*tp+fp+fn)
    fpr=div(fp,negatives)
    for field,computed in [('attack_recall_end_to_end',recall),('precision',precision),
                           ('f1',f1),('false_positive_rate',fpr)]:
        if field in r and not isclose(float(r[field]),computed,rel_tol=1e-8,abs_tol=1e-8):
            raise ValueError(f'E13 saved {field} inconsistent with confusion matrix')
    return {'topology':r['topology'],'method':r['method'],
            'flow_count':v['flows'],'attack_count':positives,'benign_count':negatives,
            'visible_flow_count':vis_all,'visible_flow_fraction':div(vis_all,v['flows']),
            'visible_attack_count':vis_attack,'attack_visibility_fraction':div(vis_attack,positives),
            'true_positives':tp,'false_positives':fp,'true_negatives':v['true_negatives'],
            'false_negatives':fn,'missed_no_sensor_observation':missed_due_to_route,
            'missed_observed_but_not_alerted':missed_at_detector,
            'recall_given_attack_visible':div(tp,vis_attack),
            'end_to_end_attack_recall':recall,'precision':precision,'f1':f1,
            'false_positive_rate':fpr,
            'interpretation':('VERY_LOW_RECALL' if recall<=.05 else
                              'LOW_RECALL' if recall<.5 else 'DESCRIPTIVE_ONLY')}
