#!/usr/bin/env python3
"""E17: verify E16 and audit day shift, per-attack-label recall and paired overlay differences.

The script is *post hoc*: it never fits a detector, updates the threshold or modifies
E16. Label-group rates are descriptive on the previously examined Thursday/Friday
records, NOT a new independent test or production detection guarantee.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(ROOT/'src'))
from run_e12_empirical_ids import chunks,hash_file,numerical_features
from run_e16_evidence_check import check_detector,check_iforest_reference,check_overlay
from sensorplacement.e17_audit import (aggregate_confusions,metrics_from_counts,
    numeric_confusion,summarise_overlay,paired_attack_intervals)


def read_csv(path):
    with Path(path).open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))


def write_csv(path,records,fields=None):
    if not records:return
    with Path(path).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(records[0]),extrasaction='ignore')
        w.writeheader();w.writerows(records)


def label_breakdown(root, source_manifest, *, chunk_size=30000):
    """Re-infer on unchanged Thu/Fri CSVs, retaining each original attack label."""
    import joblib
    import numpy as np
    if chunk_size<10:raise ValueError('Chunk size too small')
    src=root/'results/E16_supervised_ids'
    if hash_file(src/'model.joblib')!=source_manifest['model_sha256']:
        raise ValueError('Local model has changed')
    # joblib uses pickle; load ONLY model generated locally by the trusted E16 training script.
    artifact=joblib.load(src/'model.joblib')
    model=artifact['model'];imp=artifact['imputer'];features=artifact['features']
    threshold=float(artifact['threshold'])
    if features!=source_manifest['feature_names'] or abs(threshold-source_manifest['threshold'])>1e-12:
        raise ValueError('Model feature schema or threshold changed')
    result=[]
    for partition in ('validation','test'):
        for pathstr in source_manifest['source_files_by_partition'][partition]:
            p=Path(pathstr)
            counts=defaultdict(lambda:[0,0])
            for frame in chunks(p,features,chunk_size):
                labels=frame['Label'].astype(str).str.strip().str.upper().to_numpy()
                prediction=model.predict_proba(imp.transform(numerical_features(frame,features)))[:,1]>threshold
                unique,encoded=np.unique(labels,return_inverse=True)
                for i,label in enumerate(unique):
                    mask=encoded==i
                    counts[label][0]+=int(mask.sum())
                    counts[label][1]+=int(prediction[mask].sum())
            for label,(n,flagged) in sorted(counts.items()):
                result.append({'partition':partition,'filename':p.name,'label':label,
                    'attack_label':int(label!='BENIGN'),'rows':n,
                    'flagged_as_attack':flagged,'detection_rate':flagged/n if n else 0.0,
                    'interpretation':'benign false-positive rate' if label=='BENIGN' else 'attack-family recall'})
    return result


def run(root:Path,output:Path, *, bootstrap:int=2000, seed:int=171805,
        class_breakdown:bool=False, chunk_size:int=30000):
    for title,fn in [('supervised detector',check_detector),('matched-Friday IF',check_iforest_reference),('TCP relay',check_overlay)]:
        status,message=fn(root)
        print(f'{status:<7} E16 {title}: {message}')
        if status!='PASS':raise ValueError('E16 must be fully verified before E17: '+title)
    src=root/'results/E16_supervised_ids'
    model_info=json.loads((src/'manifest.json').read_text('utf8'))
    base_info=json.loads((src/'iforest_friday_reference.json').read_text('utf8'))
    overlay=root/'results/E16_supervised_overlay'
    overlay_info=json.loads((overlay/'manifest.json').read_text('utf8'))
    rawfiles=read_csv(src/'per_file_metrics.csv')
    by_file=[]
    for r in rawfiles:
        recomputed=metrics_from_counts(r)
        if any(abs(float(r[k])-recomputed[k])>1e-8 for k in
            ('attack_recall','precision','f1','false_positive_rate')):
            raise ValueError('E16 per-file results do not reconcile')
        by_file.append({'partition':r['partition'],'filename':r['filename'],**recomputed})
    for partition,key in [('Thursday validation','validation_metrics'),('Friday final test','friday_test_metrics')]:
        rows=[r for r in rawfiles if r['partition']==partition]
        agg=aggregate_confusions(rows)
        source=model_info[key]
        if any(agg[k]!=source[k] for k in ('true_positives','false_positives','true_negatives','false_negatives')):
            raise ValueError(f'{partition} aggregation does not match manifest')
    friday=model_info['friday_test_metrics'];iforest=base_info['friday_metrics']
    if friday['observations']!=iforest['observations'] or friday['attack_flows']!=iforest['attack_flows']:
        raise ValueError('Detectors did not evaluate exactly the same Friday flows')
    comparisons=[]
    for metric in ('attack_recall','false_positive_rate','precision','f1','roc_auc'):
        comparisons.append({'metric':metric,'supervised_RF':friday[metric],
             'unsupervised_IF':iforest[metric],'RF_minus_IF':friday[metric]-iforest[metric],
             'units':'AUC' if metric=='roc_auc' else 'fraction (multiply by 100 for percentage points)'})
    day_shift=[]
    for key,title in [('validation_metrics','Thursday validation'),('friday_test_metrics','Friday final test')]:
        m=model_info[key]
        day_shift.append({'partition':title,'observations':m['observations'],
            'attack_flows':m['attack_flows'],'benign_flows':m['benign_flows'],
            'attack_prevalence':m['attack_flows']/m['observations'],
            'attack_recall':m['attack_recall'],'precision':m['precision'],
            'f1':m['f1'],'false_positive_rate':m['false_positive_rate'],
            'roc_auc':m['roc_auc']})
    placement=[];paired=[]
    for idx,topo in enumerate(('Aarnet','Geant2012','Garr201201')):
        source=read_csv(overlay/topo/'per_flow_results.csv')
        summaries,truths=summarise_overlay(source)
        original={r['method']:r for r in read_csv(overlay/topo/'summary.csv')}
        for row in summaries:
            r=original[row['method']]
            if (int(r['true_positives'])!=row['true_positives'] or
                int(r['attacks_missed_route'])!=row['attacks_missed_route'] or
                int(r['attacks_missed_detector'])!=row['attacks_missed_detector']):
                raise ValueError('E16 recorded placement counts do not match raw observations')
            placement.append({'topology':topo,**row})
        for method,baseline in [('GA_reference','BPSO_reference'),('GA_reference','random_search'),
                                ('GA_reference','greedy'),('BPSO_reference','random_search')]:
            paired.append({'topology':topo,**paired_attack_intervals(source,method=method,
                       baseline=baseline,repeats=bootstrap,seed=seed+idx)})
    output.mkdir(parents=True,exist_ok=True)
    filenames={
      'day_shift.csv':day_shift,'per_file_metrics_verified.csv':by_file,
      'matched_friday_comparison.csv':comparisons,'overlay_failure_decomposition.csv':placement,
      'paired_placement_intervals.csv':paired,
    }
    if class_breakdown:
        labels=label_breakdown(root,model_info,chunk_size=chunk_size)
        filenames['per_attack_label_detection.csv']=labels
        for partition in ('validation','test'):
            rows=[r for r in labels if r['partition']==partition]
            expected=model_info['validation_metrics' if partition=='validation' else 'friday_test_metrics']
            benign=sum(r['rows'] for r in rows if r['label']=='BENIGN')
            attack=sum(r['rows'] for r in rows if r['label']!='BENIGN')
            benign_alert=sum(r['flagged_as_attack'] for r in rows if r['label']=='BENIGN')
            attack_alert=sum(r['flagged_as_attack'] for r in rows if r['label']!='BENIGN')
            if (benign,attack,benign_alert,attack_alert)!=(expected['benign_flows'],expected['attack_flows'],
                                                   expected['false_positives'],expected['true_positives']):
                raise ValueError(f'Per-label results fail to reconcile {partition}')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    labels=['Thursday','Friday']
    axes[0].bar(labels,[r['attack_recall'] for r in day_shift])
    axes[0].set_ylim(0,1);axes[0].yaxis.set_major_formatter(PercentFormatter(1))
    axes[0].set_title('E16: day-to-day attack recall')
    topolist=['Aarnet','Geant2012','Garr201201']
    algorithms=['GA_reference','BPSO_reference','random_search','greedy']
    bykey={(r['topology'],r['method']):r for r in placement}
    import numpy as np
    x=np.arange(3);width=.2
    for i,method in enumerate(algorithms):
        vals=[bykey[(topo,method)]['attack_recall'] for topo in topolist]
        axes[1].bar(x+(i-1.5)*width,vals,width,label=method)
    axes[1].set_xticks(x,topolist);axes[1].set_ylim(0,1)
    axes[1].yaxis.set_major_formatter(PercentFormatter(1));axes[1].set_title('E16: observed-overlay recall')
    axes[1].legend(fontsize=7)
    fig.suptitle('E17 descriptive audit — no new or tuned test results')
    fig.tight_layout();fig.savefig(output/'e17_diagnostic.png',dpi=160);plt.close(fig)
    for name,data in filenames.items():write_csv(output/name,data)
    aud={
      'experiment_id':'E17_descriptive_postrun_audit',
      'new_model_training':False,'new_independent_evaluation':False,
      'test_threshold_changed':False,'source':'verified E16 user-generated experiment results',
      'source_e16_detector_sha256':hash_file(src/'manifest.json'),
      'source_e16_iforest_sha256':hash_file(src/'iforest_friday_reference.json'),
      'source_e16_overlay_sha256':hash_file(overlay/'manifest.json'),
      'input_CIC_dataset_not_redistributed':True,'physical_network_validation':False,
      'pairing_assumption':'Same 100 sampled malicious flow IDs and same emulator routes across placements',
      'bootstrap_scope':'Resampling the observed flow sample only; not network topologies or attack families',
      'class_breakdown_performed':bool(class_breakdown),'bootstrap_repeats':bootstrap,
      'files_sha256':{name:hash_file(output/name) for name in [*filenames,'e17_diagnostic.png']},
      'generated_utc':datetime.now(timezone.utc).isoformat(),
      'cautions':['Thursday/Friday contain different attack families and attack prevalence',
          'Friday has been inspected; all additional analyses are descriptive not a new hold-out',
          'Equal flow samples and synthetic shortest-path routes do not represent live network deployment',
          'CIC-IDS2017 uses controlled historical traffic; dataset authenticity requires independent provenance check'],
    }
    (output/'manifest.json').write_text(json.dumps(aud,indent=2,allow_nan=False),encoding='utf8')
    print('\nFriday detector comparison (same flows):')
    for r in comparisons:
        print(f'  {r["metric"]:<20} RF {r["supervised_RF"]:.4f}  IF {r["unsupervised_IF"]:.4f}  change {r["RF_minus_IF"]:+.4f}')
    print('\nDay shift (evaluate without retuning):')
    for r in day_shift:
        print(f'  {r["partition"]:<20} recall {r["attack_recall"]:.2%}, prevalence {r["attack_prevalence"]:.2%}, FPR {r["false_positive_rate"]:.2%}')
    print('\nGA vs random: paired attack recall differences and within-sample bootstrap intervals:')
    for r in paired:
        if r['method']=='GA_reference' and r['comparison']=='random_search':
            print(f'  {r["topology"]:<11} {r["recall_difference_pp"]:+.1f} pp; [{r["bootstrap_low_pp"]:+.1f}, {r["bootstrap_high_pp"]:+.1f}] pp')
    print('Output:',output)
    print('CAUTION: Descriptive, post hoc analysis only; NOT new independent IDS or physical topology validation.')
    return aud


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root',type=Path,default=ROOT)
    parser.add_argument('--output-root',type=Path,default=None)
    parser.add_argument('--class-breakdown',action='store_true',help='Re-score genuine Thursday/Friday flow files by original attack label')
    parser.add_argument('--chunk-size',type=int,default=30000)
    parser.add_argument('--bootstrap',type=int,default=2000)
    parser.add_argument('--seed',type=int,default=171805)
    args=parser.parse_args(argv)
    out=args.output_root or args.project_root/'results/E17_postrun_audit'
    try:
        run(args.project_root,out,bootstrap=args.bootstrap,seed=args.seed,
           class_breakdown=args.class_breakdown,chunk_size=args.chunk_size)
    except (ValueError,OSError,KeyError,IndexError,TypeError) as err:
        print(f'E17 failed: {err}',file=sys.stderr)
        return 2
    return 0

if __name__=='__main__':raise SystemExit(main())
