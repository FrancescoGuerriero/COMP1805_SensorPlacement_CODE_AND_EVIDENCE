"""E17 post-hoc descriptive analyses of verified E16 experiments.

No model fitting, threshold changes, source CSV modifications or new test data.
The paired resampling only quantifies uncertainty conditional on the *same sampled
Friday flows and synthetic routes*; it does not generalise to live networks.
"""
from __future__ import annotations

from collections import defaultdict
from math import isclose


def numeric_confusion(row):
    keys=('true_positives','false_positives','true_negatives','false_negatives')
    values={key:int(row[key]) for key in keys}
    if min(values.values()) < 0:
        raise ValueError('Negative confusion-matrix count')
    return values


def metrics_from_counts(row):
    c=numeric_confusion(row)
    tp,fp,tn,fn=(c[k] for k in ('true_positives','false_positives','true_negatives','false_negatives'))
    div=lambda a,b: float(a/b) if b else 0.0
    precision=div(tp,tp+fp); recall=div(tp,tp+fn)
    return {'observations':tp+fp+tn+fn,'attack_flows':tp+fn,'benign_flows':tn+fp,
            'attack_prevalence':div(tp+fn,tp+fp+tn+fn),'attack_recall':recall,
            'precision':precision,'f1':div(2*precision*recall,precision+recall),
            'false_positive_rate':div(fp,fp+tn),'balanced_accuracy':
            (recall+div(tn,tn+fp))/2,**c}


def summarise_overlay(rows, *, expected_methods=None):
    """Reconcile per-flow classifications without relying on published means."""
    expected_methods=set(expected_methods or ('GA_reference','BPSO_reference','random_search','greedy'))
    grouped=defaultdict(list)
    flow_truth={}
    seen=set()
    for row in rows:
        method=str(row['method']);fid=int(row['flow_id'])
        if method not in expected_methods:raise ValueError('Unexpected placement method')
        key=method,fid
        if key in seen:raise ValueError('Duplicated placement/flow observation')
        seen.add(key)
        truth=bool(int(row['truth_attack']));visible=bool(int(row['visible']));alert=bool(int(row['alert']))
        if alert and not visible:raise ValueError('Cannot alert when no sensor observed the flow')
        if fid in flow_truth and truth != flow_truth[fid]:raise ValueError('Ground truth differs by placement')
        flow_truth[fid]=truth
        grouped[method].append((fid,truth,visible,alert))
    if set(grouped)!=expected_methods:raise ValueError('Missing placement method')
    ids=set(flow_truth)
    if len(ids)<10 or not any(flow_truth.values()) or all(flow_truth.values()):
        raise ValueError('Need both benign and attack flow records')
    results=[]
    for method,items in sorted(grouped.items()):
        if {r[0] for r in items}!=ids:raise ValueError('Methods were not evaluated on identical flow IDs')
        tp=sum(t and a for _,t,_,a in items)
        fp=sum(not t and a for _,t,_,a in items)
        tn=sum(not t and not a for _,t,_,a in items)
        fn=sum(t and not a for _,t,_,a in items)
        vis_attack=sum(t and v for _,t,v,_ in items)
        invisible_attack=sum(t and not v for _,t,v,_ in items)
        missed_detector=sum(t and v and not a for _,t,v,a in items)
        out=metrics_from_counts(dict(true_positives=tp,false_positives=fp,true_negatives=tn,false_negatives=fn))
        if fn!=invisible_attack+missed_detector:raise ValueError('False negatives do not decompose')
        results.append({'method':method,**out,
            'attack_visible_flows':vis_attack,'attacks_missed_route':invisible_attack,
            'attacks_missed_detector':missed_detector,
            'attack_visibility_rate':vis_attack/out['attack_flows'],
            'recall_given_visibility':tp/vis_attack if vis_attack else 0.0})
    return results,flow_truth


def paired_attack_intervals(rows, *, method='GA_reference', baseline='random_search', repeats=2000, seed=171805):
    """Paired bootstrap of observed detection difference, using shared attack flow IDs.

    Conditioned on original sampled attacks / routes. Not a population-level CI.
    """
    import numpy as np
    if repeats < 100:raise ValueError('Need at least 100 bootstrap replicates')
    grouped=defaultdict(dict);truths={}
    for row in rows:
        k=row['method'];fid=int(row['flow_id']);t=bool(int(row['truth_attack']))
        if fid in truths and t!=truths[fid]:raise ValueError('Inconsistent ground truth')
        truths[fid]=t
        if fid in grouped[k]:raise ValueError('Duplicate flow ID')
        grouped[k][fid]=bool(int(row['alert']))
    attacked=sorted(fid for fid,t in truths.items() if t)
    if not attacked:raise ValueError('No attack flows')
    if set(grouped[method])!=set(grouped[baseline]) or set(grouped[method])!=set(truths):
        raise ValueError('Comparators require same flow IDs')
    diffs=np.asarray([int(grouped[method][fid])-int(grouped[baseline][fid]) for fid in attacked],dtype=float)
    rng=np.random.default_rng(seed)
    boot=np.empty(repeats)
    for i in range(repeats):
        boot[i]=np.mean(diffs[rng.integers(0,len(diffs),len(diffs))])
    low,high=np.quantile(boot,[.025,.975])
    return {'method':method,'comparison':baseline,'attack_flows':len(attacked),
        'recall_difference_pp':100*float(diffs.mean()),
        'bootstrap_low_pp':100*float(low),'bootstrap_high_pp':100*float(high),
        'bootstrap_repeats':repeats,'bootstrap_seed':seed,
        'scope':'Within-sample paired bootstrap; fixed emulated routes, not external generalisation'}


def aggregate_confusions(rows):
    counts={key:0 for key in ('true_positives','false_positives','true_negatives','false_negatives')}
    for r in rows:
        for key,val in numeric_confusion(r).items():counts[key]+=val
    return metrics_from_counts(counts)
