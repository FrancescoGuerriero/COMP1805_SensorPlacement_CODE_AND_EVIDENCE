"""E16 flow-level supervised IDS helpers; never claim physical network validation.

Only numerical CIC-IDS2017 flow FEATURES are used.  Label is the target and
must not enter the feature matrix. Day-separated evaluation is enforced by the
runner. The Friday evaluation files are never used to fit or calibrate.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path


def inspect_common_features(files):
    from run_e12_empirical_ids import inspect_columns, FEATURES
    common = set(FEATURES)
    for path in files:
        _, cols = inspect_columns(path)
        common &= set(cols)
    chosen = [f for f in FEATURES if f in common]
    if len(chosen) < 8:
        raise ValueError(f'Only {len(chosen)} common CIC numerical features; need at least eight')
    return chosen


def validate_day_splits(training, validation, test, *, check_hashes=False):
    """Refuse overlapping inputs and wrong-day assignment before any model fit."""
    from run_e12_empirical_ids import hash_file
    groups = {'training': (training, ('tuesday', 'wednesday')),
              'validation': (validation, ('thursday',)),
              'test': (test, ('friday',))}
    if not all(files for files, _ in groups.values()):
        raise ValueError('Need nonempty Tuesday/Wednesday, Thursday and Friday partitions')
    paths = []
    for phase, (files, accepted_days) in groups.items():
        for p in files:
            path = Path(p).resolve(strict=True)
            if not any(path.name.lower().startswith(day) for day in accepted_days):
                raise ValueError(f'Wrong-day {phase} file: {path.name}')
            if path.suffix.lower() != '.csv':
                raise ValueError('Use original CIC-IDS2017 CSV files, not compressed archives')
            paths.append(path)
    if len(set(paths)) != len(paths):
        raise ValueError('Duplicate file across training/validation/test partitions')
    if check_hashes and len(set(map(hash_file, paths))) != len(paths):
        raise ValueError('Identical CSV content appears in multiple partitions')
    return paths


def sample_stratified(files, features, per_class, seed, chunk_size):
    """Deterministic uniform-priority reservoir per class across input files.

    Sampling is class-balanced for training and overlay demonstration only;
    original Friday prevalence must be evaluated on *all* Friday rows.
    """
    import numpy as np
    import pandas as pd
    from run_e12_empirical_ids import chunks, numerical_features

    if per_class < 1 or chunk_size < 1:
        raise ValueError('Positive reservoir size and chunk size required')
    rng = np.random.default_rng(seed)
    retained = {False: None, True: None}
    total = Counter()
    for path in files:
        for part in chunks(path, features, chunk_size):
            labels = part['Label'].astype(str).str.strip().str.upper().ne('BENIGN').to_numpy()
            numeric = numerical_features(part, features)
            priority = rng.random(len(part))
            for attack in (False, True):
                indices = np.flatnonzero(labels == attack)
                total['ATTACK' if attack else 'BENIGN'] += len(indices)
                if not len(indices):
                    continue
                n = min(per_class, len(indices))
                ids = indices[np.argpartition(priority[indices], n-1)[:n]]
                candidate = numeric.iloc[ids].copy()
                candidate['_priority'] = priority[ids]
                current = retained[attack]
                joined = candidate if current is None else pd.concat([current, candidate], ignore_index=True)
                retained[attack] = joined.nsmallest(per_class, '_priority').reset_index(drop=True)
    if any(x is None or len(x) < 2 for x in retained.values()):
        raise ValueError('Both benign and attack classes need at least two source records')
    frames = []
    for attack in (False, True):
        x = retained[attack].drop(columns='_priority').copy()
        x['__truth_attack'] = int(attack)
        frames.append(x)
    combined = pd.concat(frames, ignore_index=True)
    combined = combined.iloc[np.random.default_rng(seed+1).permutation(len(combined))].reset_index(drop=True)
    return combined, dict(total)


def eval_probabilities(files, features, imputer, model, threshold, chunk_size):
    """Return complete daily confusion counts and probabilities; no subsampling."""
    import numpy as np
    from sklearn.metrics import roc_auc_score, average_precision_score
    from run_e12_empirical_ids import chunks, numerical_features, metric_from_counts

    by_file = []
    all_probs, all_truths = [], []
    for path in files:
        tp=fp=tn=fn=0
        counted_labels = Counter()
        for part in chunks(path, features, chunk_size):
            label = part['Label'].astype(str).str.strip()
            counted_labels.update(label.tolist())
            truth = label.str.upper().ne('BENIGN').to_numpy()
            probability = model.predict_proba(imputer.transform(numerical_features(part, features)))[:,1]
            prediction = probability > threshold
            tp += int((prediction & truth).sum())
            fp += int((prediction & ~truth).sum())
            tn += int((~prediction & ~truth).sum())
            fn += int((~prediction & truth).sum())
            all_probs.append(probability)
            all_truths.append(truth)
        metrics = metric_from_counts(tp,fp,tn,fn)
        by_file.append({'filename':Path(path).name, **metrics,
                        'observed_labels':dict(sorted(counted_labels.items()))})
    y = np.concatenate(all_truths) if all_truths else np.array([], dtype=bool)
    p = np.concatenate(all_probs) if all_probs else np.array([], dtype=float)
    if len(y) < 10 or not y.any() or y.all():
        raise ValueError('Complete evaluation must contain both BENIGN and attack traffic')
    sums = {field: sum(item[field] for item in by_file) for field in
            ('true_positives','false_positives','true_negatives','false_negatives')}
    metrics = metric_from_counts(sums['true_positives'],sums['false_positives'],sums['true_negatives'],sums['false_negatives'])
    metrics.update({'roc_auc':float(roc_auc_score(y,p)),
                    'average_precision':float(average_precision_score(y,p)),
                    'threshold':float(threshold)})
    return metrics, by_file
