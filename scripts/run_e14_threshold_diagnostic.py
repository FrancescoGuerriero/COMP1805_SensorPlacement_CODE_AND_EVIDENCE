#!/usr/bin/env python3
"""E14: prespecified Isolation Forest threshold sweep; no Tuesday-label calibration.

The detector is trained on Monday BENIGN flows, and thresholds are fixed by a
Monday-only held-out benign calibration set. Tuesday labels are used ONLY for
final diagnostic scoring. This is descriptive test-set sensitivity, NOT a
separately validated deployable threshold optimisation.

Dataset files are not included in the project. Do not report synthetic tests as
empirical IDS results. E14 does not validate topology sensor placement.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from run_e12_empirical_ids import (  # noqa: E402
    chunks, hash_file, inspect_columns, metric_from_counts, numerical_features,
    reservoir_benign,
)

DEFAULT_LEVELS = (0.01, 0.025, 0.05, 0.10, 0.20, 0.30)


def validate_levels(levels):
    levels = tuple(float(x) for x in levels)
    if not levels or len(set(levels)) != len(levels) or any(not 0 < x < 0.5 for x in levels):
        raise ValueError('FPR levels must be distinct values strictly between 0 and 0.5')
    return levels


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError('Cannot write empty result table')
    with path.open('w', newline='', encoding='utf8') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(train_csv: Path, eval_csv: Path, output_root: Path, *,
        sample_size: int = 30000, seed: int = 1805, chunk_size: int = 30000,
        min_eval_rows: int = 1000, levels=DEFAULT_LEVELS) -> dict:
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from sklearn.ensemble import IsolationForest
    from sklearn.impute import SimpleImputer
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import train_test_split

    levels = validate_levels(levels)
    if sample_size < 200 or chunk_size < 1:
        raise ValueError('Require >=200 sampled Monday rows and positive chunk size')
    train_csv = Path(train_csv).resolve(strict=True)
    eval_csv = Path(eval_csv).resolve(strict=True)
    if train_csv == eval_csv or hash_file(train_csv) == hash_file(eval_csv):
        raise ValueError('Monday training and Tuesday test must be separate files')
    if 'monday' not in train_csv.name.lower() or 'tuesday' not in eval_csv.name.lower():
        raise ValueError('Require separate Monday benign and Tuesday test CSV files')
    _, train_names = inspect_columns(train_csv)
    _, test_names = inspect_columns(eval_csv)
    features = [f for f in train_names if f in test_names]
    if len(features) < 8:
        raise ValueError('At least eight common CIC-IDS2017 features are required')

    sampled, monday_rows = reservoir_benign(train_csv, features, sample_size, seed, chunk_size)
    if len(sampled) < 200:
        raise ValueError('Insufficient sampled Monday benign traffic')
    fit_part, benign_calibration = train_test_split(sampled, test_size=0.25, random_state=seed)
    imputer = SimpleImputer(strategy='median', keep_empty_features=True)
    Xfit = imputer.fit_transform(fit_part)
    Xcal = imputer.transform(benign_calibration)
    model = IsolationForest(n_estimators=100, max_samples=min(256, len(fit_part)),
                            contamination='auto', random_state=seed, n_jobs=1)
    model.fit(Xfit)
    calibration_scores = model.decision_function(Xcal)
    # All thresholds are chosen before any Tuesday data or Tuesday labels are loaded.
    thresholds = {r: float(np.quantile(calibration_scores, r)) for r in levels}

    confusion = {r: dict(tp=0, fp=0, tn=0, fn=0) for r in levels}
    observed_labels = Counter()
    test_score_parts = []
    test_truth_parts = []
    for part in chunks(eval_csv, features, chunk_size):
        lab = part['Label'].astype(str).str.strip()
        truth = lab.str.upper().ne('BENIGN').to_numpy()
        observed_labels.update(lab.tolist())
        scores = model.decision_function(imputer.transform(numerical_features(part, features)))
        test_score_parts.append(scores)
        test_truth_parts.append(truth)
        for rate, threshold in thresholds.items():
            pred = scores < threshold
            counts = confusion[rate]
            counts['tp'] += int(np.sum(pred & truth))
            counts['fp'] += int(np.sum(pred & ~truth))
            counts['tn'] += int(np.sum(~pred & ~truth))
            counts['fn'] += int(np.sum(~pred & truth))
    if not test_score_parts:
        raise ValueError('No Tuesday test rows found')
    scores = np.concatenate(test_score_parts)
    truth = np.concatenate(test_truth_parts)
    if len(scores) < min_eval_rows or not truth.any() or truth.all():
        raise ValueError('Require sufficient Tuesday labelled benign and attack test rows')

    auc = float(roc_auc_score(truth, -scores))
    rows = []
    for rate in levels:
        m = metric_from_counts(**{
            'tp':confusion[rate]['tp'], 'fp':confusion[rate]['fp'],
            'tn':confusion[rate]['tn'], 'fn':confusion[rate]['fn'],
        })
        rows.append({'monday_target_fpr':rate, 'monday_threshold':thresholds[rate],
                     'tuesday_attack_recall':m['attack_recall'],
                     'tuesday_false_positive_rate':m['false_positive_rate'],
                     'tuesday_precision':m['precision'], 'tuesday_f1':m['f1'],
                     'tp':m['true_positives'], 'fp':m['false_positives'],
                     'tn':m['true_negatives'], 'fn':m['false_negatives'],
                     'tuesday_test_flows':m['observations']})
    score_stats = {}
    for label, mask in [('BENIGN', ~truth), ('ATTACK', truth)]:
        subset = scores[mask]
        score_stats[label] = {'count':int(len(subset)), 'mean':float(subset.mean()),
                              'q05':float(np.quantile(subset, 0.05)),
                              'median':float(np.median(subset)),
                              'q95':float(np.quantile(subset, 0.95))}

    output_root.mkdir(parents=True, exist_ok=True)
    write_csv(output_root/'threshold_sweep.csv', rows)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot([100*r['tuesday_false_positive_rate'] for r in rows],
            [100*r['tuesday_attack_recall'] for r in rows], 'o-')
    for r in rows:
        ax.annotate(f"{100*r['monday_target_fpr']:.1f}%", (
            100*r['tuesday_false_positive_rate'],100*r['tuesday_attack_recall']),
            xytext=(4,4), textcoords='offset points', fontsize=8)
    ax.set(xlabel='Observed Tuesday false-positive rate (%)',
           ylabel='Observed Tuesday attack recall (%)',
           title='E14 diagnostic: thresholds calibrated on Monday benign data')
    ax.grid(alpha=.25)
    fig.tight_layout()
    fig.savefig(output_root/'recall_fpr_diagnostic.png', dpi=180)
    plt.close(fig)

    manifest = {
        'experiment':'E14 threshold sensitivity diagnostic',
        'status':'measured_only_if_original_CIC_CSVs_supplied',
        'dataset':'CIC-IDS2017',
        'train_file':str(train_csv), 'test_file':str(eval_csv),
        'train_sha256':hash_file(train_csv), 'test_sha256':hash_file(eval_csv),
        'model':'IsolationForest(n_estimators=100, contamination=auto)',
        'fit_on':'Monday benign subset only',
        'calibration_on':'held-out Monday benign subset only',
        'test_on':'all Tuesday benign and attack rows; no refitting or threshold selection using Tuesday labels',
        'data_partition_note':'Monday benign train and calibration / independent Tuesday test day; Tuesday rows reused across diagnostic thresholds; exploratory comparative display',
        'seed':seed, 'monday_rows':monday_rows, 'fit_rows':len(fit_part),
        'calibration_rows':len(benign_calibration), 'test_rows':len(scores),
        'features':features, 'requested_monday_fpr_levels':list(levels),
        'tuesday_test_roc_auc':auc, 'tuesday_anomaly_scores_by_label':score_stats,
        'tuesday_labels':dict(sorted(observed_labels.items())),
        'results':rows,
        'interpretation':'Threshold sensitivity is descriptive. Do not select a best threshold using Tuesday labels and then report its Tuesday score as independent validation. A new held-out day is needed for confirmatory evaluation.',
        'not_sensor_placement_validation':True,
        'created_utc':datetime.now(timezone.utc).isoformat(),
    }
    (output_root/'manifest.json').write_text(json.dumps(manifest, indent=2, allow_nan=False),encoding='utf8')
    print(f'E14 complete: {len(scores):,} Tuesday flows; ROC AUC {auc:.4f}')
    print('Monday target FPR | Tuesday recall | Tuesday FPR | Tuesday F1')
    for r in rows:
        print(f"{r['monday_target_fpr']:>17.1%} | {r['tuesday_attack_recall']:>14.2%} | {r['tuesday_false_positive_rate']:>11.2%} | {r['tuesday_f1']:>10.2%}")
    print('Diagnostic only; a new held-out day is needed to confirm any selected threshold.')
    print('Output:',output_root)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--train-csv',type=Path,required=True)
    parser.add_argument('--eval-csv',type=Path,required=True)
    parser.add_argument('--output-root',type=Path,default=ROOT/'results/E14_detector_diagnostic')
    parser.add_argument('--sample-size',type=int,default=30000)
    parser.add_argument('--seed',type=int,default=1805)
    parser.add_argument('--chunk-size',type=int,default=30000)
    parser.add_argument('--levels',type=float,nargs='+',default=list(DEFAULT_LEVELS))
    a=parser.parse_args(argv)
    run(a.train_csv,a.eval_csv,a.output_root,sample_size=a.sample_size,
        seed=a.seed,chunk_size=a.chunk_size,levels=a.levels)


if __name__=='__main__':
    main()
