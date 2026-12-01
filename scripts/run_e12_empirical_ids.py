#!/usr/bin/env python3
"""Optional empirical flow-level IDS check using *official* CIC-IDS2017 CSVs.

This validation is intentionally separate from the COMP1805 sensor-placement
optimisation. It measures detector performance on labelled flows; it does NOT
validate where sensors should be deployed on unrelated Topology Zoo graphs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FEATURES = (
    'Destination Port', 'Flow Duration', 'Total Fwd Packets',
    'Total Backward Packets', 'Total Length of Fwd Packets',
    'Total Length of Bwd Packets', 'Fwd Packet Length Mean',
    'Bwd Packet Length Mean', 'Flow Bytes/s', 'Flow Packets/s',
    'SYN Flag Count', 'ACK Flag Count', 'Packet Length Mean',
    'Average Packet Size', 'Down/Up Ratio', 'Active Mean', 'Idle Mean',
)


def hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def inspect_columns(path: Path):
    import pandas as pd
    header = list(pd.read_csv(path, nrows=0).columns)
    mapping = {name.strip(): name for name in header}
    if 'Label' not in mapping:
        raise ValueError(f'{path.name}: missing the original CIC-IDS2017 Label column')
    keep = [feat for feat in FEATURES if feat in mapping]
    if len(keep) < 8:
        raise ValueError(f'{path.name}: expected at least eight recognised CIC-IDS2017 flow features; found {keep}')
    return mapping, keep


def chunks(path: Path, features: list[str], size: int):
    import pandas as pd
    needed = set(features) | {'Label'}
    it = pd.read_csv(path, usecols=lambda c: c.strip() in needed,
                     chunksize=size, low_memory=False)
    for part in it:
        part.columns = [c.strip() for c in part.columns]
        yield part


def numerical_features(part, features):
    import numpy as np
    import pandas as pd
    frame = part.loc[:, features].apply(pd.to_numeric, errors='coerce')
    return frame.replace([np.inf, -np.inf], np.nan)


def reservoir_benign(path, features, sample_size, seed, chunk_size):
    """Uniform fixed-size benign reservoir, streaming through Monday CSV."""
    import numpy as np
    rng = np.random.default_rng(seed)
    best_keys = np.array([], dtype=float)
    best_rows = None
    total = 0
    nonbenign = 0
    for part in chunks(path, features, chunk_size):
        labels = part['Label'].astype(str).str.strip().str.upper()
        good = labels.eq('BENIGN').to_numpy()
        total += len(part)
        nonbenign += int((~good).sum())
        if not good.any():
            continue
        selected = numerical_features(part.loc[good], features)
        keys = rng.random(len(selected))
        if best_rows is None:
            combined = selected.reset_index(drop=True)
            joined = keys
        else:
            import pandas as pd
            combined = pd.concat([best_rows, selected], ignore_index=True)
            joined = np.concatenate([best_keys, keys])
        indices = np.argsort(joined, kind='stable')[:sample_size]
        best_rows = combined.iloc[indices].reset_index(drop=True)
        best_keys = joined[indices]
    if not total or best_rows is None or len(best_rows) < 100:
        raise ValueError('Monday benign training file contains too few rows')
    if nonbenign:
        raise ValueError('Training CSV is expected to be the Monday BENIGN-only file; other labels found')
    return best_rows, int(total)


def metric_from_counts(tp: int, fp: int, tn: int, fn: int):
    n=tp+fp+tn+fn
    def fraction(a, b): return float(a/b) if b else 0.0
    recall=fraction(tp,tp+fn)
    precision=fraction(tp,tp+fp)
    f1=fraction(2*precision*recall,precision+recall)
    tnr=fraction(tn,tn+fp)
    return {
        'observations':n, 'attack_flows':tp+fn, 'benign_flows':tn+fp,
        'true_positives':tp, 'false_positives':fp,
        'true_negatives':tn, 'false_negatives':fn,
        'accuracy':fraction(tp+tn,n),
        'balanced_accuracy':(recall+tnr)/2,
        'precision':precision, 'attack_recall':recall, 'f1':f1,
        'false_positive_rate':fraction(fp,fp+tn),
    }


def run(train_path: Path, eval_path: Path, output: Path, sample_size: int=30000,
        seed: int=1805, calibration_fpr: float=.05,
        chunk_size: int=30000, min_eval_rows: int=1000):
    import numpy as np
    from sklearn.ensemble import IsolationForest
    from sklearn.impute import SimpleImputer
    from sklearn.model_selection import train_test_split

    train_path=train_path.resolve(strict=True)
    eval_path=eval_path.resolve(strict=True)
    if train_path==eval_path or hash_file(train_path)==hash_file(eval_path):
        raise ValueError('Training and evaluation CSVs must be different files and days')
    if 'monday' not in train_path.name.lower() or 'tuesday' not in eval_path.name.lower():
        raise ValueError('Use official Monday benign training and Tuesday attacks+benign files')
    train_mapping, train_features=inspect_columns(train_path)
    eval_mapping, eval_features=inspect_columns(eval_path)
    features=[c for c in train_features if c in eval_features]
    if len(features)<8:
        raise ValueError('Fewer than 8 common numeric flow features across Monday/Tuesday')

    sampled, total_train_rows=reservoir_benign(train_path,features,sample_size,seed,chunk_size)
    if len(sampled)<200:
        raise ValueError('Need at least 200 independent benign training observations')
    model_train, validation=train_test_split(sampled,test_size=0.25,random_state=seed)
    imputer=SimpleImputer(strategy='median',keep_empty_features=True)
    mtrain=imputer.fit_transform(model_train)
    mval=imputer.transform(validation)
    model=IsolationForest(n_estimators=100, max_samples=min(256,len(model_train)),
                          contamination='auto', random_state=seed, n_jobs=1)
    model.fit(mtrain)
    # Calibrate 5% FPR only against held-out benign Monday data, never Tuesday labels.
    calibration_scores=model.decision_function(mval)
    threshold=float(np.quantile(calibration_scores,calibration_fpr))
    counters=Counter()
    tp=fp=tn=fn=0
    for part in chunks(eval_path,features,chunk_size):
        true=part['Label'].astype(str).str.strip().str.upper().ne('BENIGN').to_numpy()
        labels=part['Label'].astype(str).str.strip()
        counters.update(labels.tolist())
        matrix=imputer.transform(numerical_features(part,features))
        predicted=model.decision_function(matrix)<threshold
        tp+=int((predicted & true).sum())
        fp+=int((predicted & ~true).sum())
        tn+=int((~predicted & ~true).sum())
        fn+=int((~predicted & true).sum())
    metrics=metric_from_counts(tp,fp,tn,fn)
    if metrics['observations'] < min_eval_rows:
        raise ValueError(f'Only {metrics["observations"]} eval rows; require >= {min_eval_rows}')
    if not metrics['attack_flows'] or not metrics['benign_flows']:
        raise ValueError('Tuesday evaluation needs both BENIGN and ATTACK rows')
    record={
        'experiment_id':'E12_empirical_flow_ids',
        'status':'measured_on_labelled_flows',
        'dataset':'CIC-IDS2017',
        'dataset_source_url':'https://www.unb.ca/cic/datasets/ids-2017.html',
        'provenance_verification':'source files are user supplied; hashes verify repeatability, not official provenance',
        'task':'unsupervised flow anomaly detection; NOT sensor-placement validation',
        'training_file':str(train_path),
        'evaluation_file':str(eval_path),
        'training_sha256':hash_file(train_path),
        'evaluation_sha256':hash_file(eval_path),
        'training_day':'Monday (benign only)',
        'evaluation_day':'Tuesday (benign and attack)',
        'sampling':'uniform priority reservoir of Monday benign flows; complete Tuesday evaluation',
        'training_file_rows':total_train_rows,
        'sampled_benign_rows':int(len(sampled)),
        'fitted_rows':int(len(model_train)),
        'benign_calibration_rows':int(len(validation)),
        'nominal_calibration_fpr':calibration_fpr,
        'calibrated_threshold':threshold,
        'feature_names':features,
        'detector':'IsolationForest; 100 trees, no supervised fit on attack labels',
        'seed':seed,
        'observed_test_labels':dict(sorted(counters.items())),
        'metrics':metrics,
        'sensor_placement_empirically_validated':False,
        'topology_route_mapping':'NOT AVAILABLE; CIC-IDS2017 flow capture cannot validate Topology Zoo routing',
        'created_at_utc':datetime.now(timezone.utc).isoformat(),
    }
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(record,indent=2,allow_nan=False),encoding='utf-8')
    print('E12: empirical flow-level anomaly detection completed')
    print(f'Tuesday flows: {metrics["observations"]:,} | attacks: {metrics["attack_flows"]:,} | benign: {metrics["benign_flows"]:,}')
    print(f'Attack recall: {metrics["attack_recall"]:.4f} | F1: {metrics["f1"]:.4f} | FPR: {metrics["false_positive_rate"]:.4f}')
    print('WARNING: These metrics do NOT measure accuracy of sensor placement on Topology Zoo.')
    print('Wrote:',output)
    return record


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--train-csv',type=Path,required=True)
    parser.add_argument('--eval-csv',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=ROOT/'results/E12_empirical_ids/metrics.json')
    parser.add_argument('--sample-size',type=int,default=30000)
    parser.add_argument('--seed',type=int,default=1805)
    parser.add_argument('--calibration-fpr',type=float,default=.05)
    parser.add_argument('--chunk-size',type=int,default=30000)
    args=parser.parse_args()
    if args.sample_size < 200 or not (0.001<=args.calibration_fpr<=.25) or args.chunk_size<10:
        parser.error('Invalid sample-size, calibration-fpr or chunk-size')
    run(args.train_csv,args.eval_csv,args.output,args.sample_size,args.seed,args.calibration_fpr,args.chunk_size)


if __name__=='__main__':
    main()
