#!/usr/bin/env python3
"""E16: day-separated supervised IDS benchmark using genuine CIC-IDS2017 CSVs.

Tuesday+Wednesday: labelled training. Thursday: BENIGN-only calibration at a
PREDECLARED 5% target FPR. Friday: first final evaluation; do not tune from Friday.
This is flow-level classification, NOT Topology Zoo physical network validation.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from sensorplacement.supervised_ids import (inspect_common_features,
    sample_stratified, validate_day_splits, eval_probabilities)
from run_e12_empirical_ids import hash_file, chunks, numerical_features, metric_from_counts

DAY_FILES = {
    'training': ['Tuesday-WorkingHours.pcap_ISCX.csv', 'Wednesday-workingHours.pcap_ISCX.csv'],
    'validation': ['Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv',
                   'Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv'],
    'test': ['Friday-WorkingHours-Morning.pcap_ISCX.csv',
             'Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv',
             'Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv'],
}


def locate_original_files(directory:Path):
    directory=Path(directory).resolve(strict=True)
    csvs={p.name.lower():p for p in directory.rglob('*.csv')}
    missing=[n for group in DAY_FILES.values() for n in group if n.lower() not in csvs]
    if missing:
        raise FileNotFoundError('Missing original CIC-IDS2017 CSVs in '+str(directory)+': '+', '.join(missing))
    return {g:[csvs[n.lower()] for n in names] for g,names in DAY_FILES.items()}


def _write_csv(path, rows, fields=None):
    with Path(path).open('w',newline='',encoding='utf-8') as file:
        writer=csv.DictWriter(file,fieldnames=fields or list(rows[0]))
        writer.writeheader();writer.writerows(rows)


def run(data_directory:Path, output_root:Path, *, per_class:int=15000,
        chunk_size:int=30000, seed:int=161805, target_fpr:float=.05,
        n_estimators:int=100, min_test_rows:int=1000):
    import numpy as np
    import joblib
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.impute import SimpleImputer

    if per_class<20 or chunk_size<20 or n_estimators<10 or not 0<target_fpr<.5:
        raise ValueError('Invalid sample size, chunk size, tree count or FPR target')
    groups=locate_original_files(data_directory)
    paths=validate_day_splits(groups['training'],groups['validation'],groups['test'],check_hashes=True)
    features=inspect_common_features(paths)
    arrays=[]; training_counts={}
    for i, path in enumerate(groups['training']):
        frame,counts=sample_stratified([path],features,per_class,seed+i,chunk_size)
        arrays.append(frame)
        training_counts[path.name]=counts
    import pandas as pd
    train=pd.concat(arrays,ignore_index=True)
    y=train.pop('__truth_attack').to_numpy(dtype=int)
    imputer=SimpleImputer(strategy='median',keep_empty_features=True)
    fitted=imputer.fit_transform(train)
    model=RandomForestClassifier(n_estimators=n_estimators,max_depth=18,min_samples_leaf=3,
        max_features='sqrt',class_weight='balanced_subsample',random_state=seed,n_jobs=1)
    model.fit(fitted,y)

    # Calibration is constrained to Thursday benign data. Friday is never read
    # for threshold selection, hyperparameter selection or training.
    benign_scores=[]
    validation_confusions={'tp':0,'fp':0,'tn':0,'fn':0}
    for path in groups['validation']:
        for part in chunks(path,features,chunk_size):
            truth=part['Label'].astype(str).str.strip().str.upper().ne('BENIGN').to_numpy()
            p=model.predict_proba(imputer.transform(numerical_features(part,features)))[:,1]
            benign_scores.append(p[~truth])
    scores=np.concatenate(benign_scores)
    if len(scores)<20:
        raise ValueError('Need enough Thursday benign flows to calibrate FPR')
    threshold=float(np.quantile(scores,1-target_fpr))
    valid_metrics,valid_byfile=eval_probabilities(groups['validation'],features,imputer,model,threshold,chunk_size)
    test_metrics,test_byfile=eval_probabilities(groups['test'],features,imputer,model,threshold,chunk_size)
    if test_metrics['observations']<min_test_rows:
        raise ValueError('Insufficient Friday evaluation flows')
    output_root=Path(output_root)
    output_root.mkdir(parents=True,exist_ok=True)
    model_path=output_root/'model.joblib'
    # Trusted locally produced model only. Never load joblib from unknown sources.
    joblib.dump({'model':model,'imputer':imputer,'features':features,
                 'threshold':threshold,'seed':seed},model_path,compress=3)
    _write_csv(output_root/'day_metrics.csv',
               [{'partition':'Thursday validation',**valid_metrics},
                {'partition':'Friday final test',**test_metrics}])
    _write_csv(output_root/'per_file_metrics.csv',[
        {'partition':part,'filename':d['filename'],
         **{k:v for k,v in d.items() if k not in ('filename','observed_labels')}}
        for part,items in (('Thursday validation',valid_byfile),('Friday final test',test_byfile)) for d in items])
    importance=[{'feature':f,'importance':float(v)} for f,v in sorted(zip(features,model.feature_importances_),key=lambda a:-a[1])]
    _write_csv(output_root/'feature_importance.csv',importance)
    fig,ax=plt.subplots(figsize=(8,4.5))
    ax.barh([x['feature'] for x in importance[:12][::-1]],[x['importance'] for x in importance[:12][::-1]])
    ax.set(xlabel='Random Forest feature importance (train only)',title='E16 supervised IDS: descriptive model features')
    fig.tight_layout();fig.savefig(output_root/'feature_importance.png',dpi=160);plt.close(fig)
    manifest={
        'experiment_id':'E16_supervised_day_split_CIC_IDS2017',
        'dataset':'CIC-IDS2017','source_url':'https://www.unb.ca/cic/datasets/ids-2017.html',
        'source_authenticity':'user-supplied CSVs; local hashes prove consistency, not institutional authenticity',
        'model':f'RandomForestClassifier({n_estimators} estimators, max_depth=18, min_samples_leaf=3, balanced_subsample)',
        'algorithm_fitted_on':'Tuesday and Wednesday labelled flows only',
        'calibration_on':'Thursday benign flows only, using predeclared target FPR',
        'final_evaluation_on':'all original Friday labelled flows; no model fitting or threshold selection on Friday',
        'training_uses_originally_analyzed_Tuesday':True,
        'test_day_not_previously_used_in_E12_E14':'Friday',
        'warning':'Friday has different attack families from training days; do not infer general deployment performance or unseen future threats',
        'train_source_rows_by_class':training_counts,
        'feature_names':features,'per_class_training_sample_per_file':per_class,
        'training_rows':len(y),'seed':seed,'target_calibration_fpr':target_fpr,
        'observed_validation_benign_count':len(scores),'threshold':threshold,
        'source_sha256':{str(p):hash_file(p) for p in paths},
        'source_files_by_partition':{k:list(map(str,v)) for k,v in groups.items()},
        'model_sha256':hash_file(model_path),
        'validation_metrics':valid_metrics,'friday_test_metrics':test_metrics,
        'per_file_labels':{x['filename']:x['observed_labels'] for x in valid_byfile+test_byfile},
        'files_sha256':{n:hash_file(output_root/n) for n in
             ('day_metrics.csv','per_file_metrics.csv','feature_importance.csv','feature_importance.png')},
        'labels_used_as_features':False,'physical_topology_validation':False,
        'sensor_placement_empirically_validated':False,
        'created_utc':datetime.now(timezone.utc).isoformat(),
    }
    (output_root/'manifest.json').write_text(json.dumps(manifest,indent=2,allow_nan=False),encoding='utf8')
    print('E16 day-separated supervised IDS complete')
    print('TRAIN: Tuesday + Wednesday | CALIBRATION: Thursday benign | TEST: Friday, complete files')
    for name,metrics in [('Thursday validation',valid_metrics),('Friday final',test_metrics)]:
        print(f'{name:<20} n={metrics["observations"]:,} recall={100*metrics["attack_recall"]:6.2f}% '
              f'precision={100*metrics["precision"]:6.2f}% F1={100*metrics["f1"]:6.2f}% '
              f'FPR={100*metrics["false_positive_rate"]:6.2f}% ROC-AUC={metrics["roc_auc"]:.4f}')
    print('CAUTION: This evaluates flow classification, NOT live historical-network sensor placement.')
    print('Outputs:',output_root)
    return manifest


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data-dir',type=Path,default=ROOT/'data/cicids2017')
    p.add_argument('--output-root',type=Path,default=ROOT/'results/E16_supervised_ids')
    p.add_argument('--per-class',type=int,default=15000)
    p.add_argument('--chunk-size',type=int,default=30000)
    p.add_argument('--seed',type=int,default=161805)
    p.add_argument('--target-fpr',type=float,default=.05)
    a=p.parse_args(argv)
    run(a.data_dir,a.output_root,per_class=a.per_class,chunk_size=a.chunk_size,seed=a.seed,target_fpr=a.target_fpr)

if __name__=='__main__':main()
