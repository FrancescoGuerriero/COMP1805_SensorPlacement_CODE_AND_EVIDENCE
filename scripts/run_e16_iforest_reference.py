#!/usr/bin/env python3
"""Optional E16 matched-day comparator: Monday-fitted Isolation Forest on Friday.

Uses the same Friday files as E16 Random Forest and the same CIC numeric feature
subset; no Friday labels or scores are used in fitting or Monday calibration.
Directly compares TWO detectors on the same test days, not their sensor placement.
"""
from __future__ import annotations
import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from run_e12_empirical_ids import (reservoir_benign,chunks,numerical_features,
                                   hash_file,metric_from_counts)


def run(*, model_root:Path, monday_file:Path, output_file:Path,
        sample_size:int=30000, chunk_size:int=30000,seed:int=1805,
        target_fpr:float=.05):
    import numpy as np
    from sklearn.ensemble import IsolationForest
    from sklearn.impute import SimpleImputer
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import roc_auc_score,average_precision_score
    if sample_size<200 or chunk_size<10 or not 0<target_fpr<.5:
        raise ValueError('Invalid Monday sample, chunk size or calibration target')
    root=Path(model_root)
    manifest=json.loads((root/'manifest.json').read_text('utf8'))
    friday=[Path(p) for p in manifest['source_files_by_partition']['test']]
    if (manifest['experiment_id']!='E16_supervised_day_split_CIC_IDS2017' or
        any(not p.is_file() or hash_file(p)!=manifest['source_sha256'][str(p)] for p in friday)):
        raise ValueError('Genuine Friday source CSVs do not match recorded E16 measurements')
    monday_file=Path(monday_file).resolve(strict=True)
    if not monday_file.name.lower().startswith('monday') or monday_file in friday:
        raise ValueError('Baseline must use original Monday BENIGN-only training CSV')
    features=manifest['feature_names']
    benign,total=reservoir_benign(monday_file,features,sample_size,seed,chunk_size)
    fit,cal=train_test_split(benign,test_size=.25,random_state=seed)
    imp=SimpleImputer(strategy='median',keep_empty_features=True)
    model=IsolationForest(n_estimators=100,max_samples=min(256,len(fit)),
                          contamination='auto',random_state=seed,n_jobs=1)
    model.fit(imp.fit_transform(fit))
    threshold=float(np.quantile(model.decision_function(imp.transform(cal)),target_fpr))
    tp=fp=tn=fn=0
    all_y=[];all_scores=[]
    for file in friday:
        for part in chunks(file,features,chunk_size):
            y=part['Label'].astype(str).str.strip().str.upper().ne('BENIGN').to_numpy()
            score=model.decision_function(imp.transform(numerical_features(part,features)))
            flagged=score < threshold
            tp+=int((flagged & y).sum());fp+=int((flagged & ~y).sum())
            tn+=int((~flagged & ~y).sum());fn+=int((~flagged & y).sum())
            all_y.append(y);all_scores.append(-score)
    y=np.concatenate(all_y);scores=np.concatenate(all_scores)
    metrics=metric_from_counts(tp,fp,tn,fn)
    metrics.update({'roc_auc':float(roc_auc_score(y,scores)),
                    'average_precision':float(average_precision_score(y,scores))})
    manifest_out={
        'experiment_id':'E16_monday_IsolationForest_friday_reference',
        'purpose':'same-day Friday comparison with supervised E16 detector',
        'model':'100-tree IsolationForest, trained Monday benign only',
        'calibration':'held-out Monday benign only',
        'no_friday_training_or_threshold_selection':True,
        'friday_source_sha256':{str(p):hash_file(p) for p in friday},
        'monday_source_sha256':hash_file(monday_file),
        'features':features,'seed':seed,'target_fpr':target_fpr,
        'monday_source_rows':total,'sampled_rows':len(benign),
        'friday_metrics':metrics,'physical_topology_validation':False,
        'model_manifest_sha256':hash_file(root/'manifest.json'),
        'created_utc':datetime.now(timezone.utc).isoformat(),
    }
    output_file=Path(output_file);output_file.parent.mkdir(parents=True,exist_ok=True)
    output_file.write_text(json.dumps(manifest_out,indent=2,allow_nan=False),encoding='utf8')
    print(f'E16 matched-Friday Isolation Forest: recall={metrics["attack_recall"]:.2%}; '
          f'FPR={metrics["false_positive_rate"]:.2%}; F1={metrics["f1"]:.2%}; '
          f'ROC-AUC={metrics["roc_auc"]:.4f}')
    print('Compare against E16 supervised Friday metrics, NOT E12 Tuesday results.')
    return manifest_out


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model-root',type=Path,default=ROOT/'results/E16_supervised_ids')
    p.add_argument('--monday-csv',type=Path,default=ROOT/'data/cicids2017/MachineLearningCSV/MachineLearningCVE/Monday-WorkingHours.pcap_ISCX.csv')
    p.add_argument('--output',type=Path,default=ROOT/'results/E16_supervised_ids/iforest_friday_reference.json')
    p.add_argument('--sample-size',type=int,default=30000)
    p.add_argument('--chunk-size',type=int,default=30000)
    a=p.parse_args(argv)
    run(model_root=a.model_root,monday_file=a.monday_csv,output_file=a.output,
        sample_size=a.sample_size,chunk_size=a.chunk_size)

if __name__=='__main__':main()
