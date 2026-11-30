#!/usr/bin/env python3
"""E18: reproducible *exploratory* paired analysis of existing E15 results.

Only recomputes E15 evidence; no new placements, independent dataset or IDS
measurements are generated.  Pairs stochastic runs by the recorded random seed.
Intervals use a paired percentile bootstrap over seeds and are NOT adjusted
for the many configurations and comparisons explored in E15.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
STOCHASTIC = ('GA', 'BPSO', 'random_search')
COMPARISONS = (('GA', 'BPSO'), ('GA', 'random_search'), ('BPSO', 'random_search'))
METRICS = ('coverage', 'stress_coverage')


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError('No evidence rows to write')
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bootstrap_paired_differences(differences, *, repetitions: int = 4000,
                                 seed: int = 180518, confidence: float = 0.95) -> dict:
    """Resample *pairs*, never independently resample A and B."""
    d = np.asarray(differences, dtype=float)
    if d.ndim != 1 or d.size < 2 or not np.isfinite(d).all():
        raise ValueError('Expected >= 2 finite paired differences')
    if repetitions < 100 or not (0.5 < confidence < 1):
        raise ValueError('Invalid bootstrap settings')
    gen = np.random.default_rng(seed)
    means = np.empty(repetitions)
    for i in range(repetitions):
        means[i] = d[gen.integers(0, d.size, d.size)].mean()
    alpha = 1 - confidence
    lo, hi = np.quantile(means, [alpha/2, 1-alpha/2])
    tol = 1e-12
    return {'mean_difference': float(d.mean()),
            'median_difference': float(np.median(d)),
            'sd_difference': float(np.std(d, ddof=1)),
            'lower_ci': float(lo), 'upper_ci': float(hi),
            'wins_a': int(np.count_nonzero(d > tol)),
            'ties': int(np.count_nonzero(np.abs(d) <= tol)),
            'wins_b': int(np.count_nonzero(d < -tol)),
            'ci_excludes_zero': bool(lo > 0 or hi < 0)}


def verify_e15(root: Path) -> tuple[dict, dict, dict, list[dict], list[dict]]:
    source = root / 'results/E15_scenario_stress'
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf8'))
    runs = read_csv(source / 'runs.csv')
    summary = read_csv(source / 'summary.csv')
    deterministic = read_csv(source / 'deterministic_references.csv')
    if not runs or not summary or not deterministic:
        raise ValueError('Missing E15 source evidence')
    if len(runs) != int(manifest['total_stochastic_runs']):
        raise ValueError('E15 manifest run count mismatch')
    if sum(int(r['evaluations']) for r in runs) != int(manifest['total_optimisation_evaluations']):
        raise ValueError('E15 manifest evaluation count mismatch')
    groups = defaultdict(lambda: defaultdict(dict))
    budget = int(manifest['evaluation_budget_per_stochastic_run'])
    seeds = set(map(int, manifest['seeds']))
    for row in runs:
        group = (row['topology'], int(row['sensors_allowed']), int(row['paths_per_pair']))
        method = row['algorithm']
        seed = int(row['seed'])
        if method not in STOCHASTIC or seed not in seeds:
            raise ValueError('E15 contains unknown algorithm or seed')
        if seed in groups[group][method]:
            raise ValueError('Duplicate E15 algorithm/seed in configuration')
        if int(row['evaluations']) != budget:
            raise ValueError('Unequal optimisation budgets')
        selected = row['sensors'].split(';')
        if len(selected) != group[1] or len(set(selected)) != len(selected):
            raise ValueError('Invalid saved placement')
        for metric in METRICS:
            val = float(row[metric])
            if not math.isfinite(val) or not (0 <= val <= 1+1e-10):
                raise ValueError('Invalid coverage measurement')
        groups[group][method][seed] = row
    expected = {(t['name'], int(k), int(cap)) for t in manifest['topologies']
                for k in manifest['sensor_budgets'] for cap in manifest['path_caps']}
    if set(groups) != expected:
        raise ValueError('Missing or extraneous E15 scenario groups')
    for group, methods in groups.items():
        if set(methods) != set(STOCHASTIC):
            raise ValueError(f'Incomplete methods in {group}')
        if any(set(rows) != seeds for rows in methods.values()):
            raise ValueError(f'Unpaired E15 seeds in {group}')
    smap = {}
    for row in summary:
        group = (row['topology'], int(row['sensors_allowed']), int(row['paths_per_pair']))
        key = (*group, row['algorithm'])
        if key in smap or group not in groups or row['algorithm'] not in STOCHASTIC:
            raise ValueError('Duplicate or invalid summary entry')
        smap[key] = row
        vals = [float(x['coverage']) for x in groups[group][row['algorithm']].values()]
        stress = [float(x['stress_coverage']) for x in groups[group][row['algorithm']].values()]
        if (not math.isclose(statistics.mean(vals), float(row['mean_coverage']), abs_tol=1e-10) or
            not math.isclose(statistics.mean(stress), float(row['mean_stress_coverage']), abs_tol=1e-10)):
            raise ValueError(f'E15 summary does not reconcile: {key}')
    if len(smap) != 3 * len(groups):
        raise ValueError('E15 summary has missing rows')
    dmap = {}
    for row in deterministic:
        key = (row['topology'], int(row['sensors_allowed']), int(row['paths_per_pair']), row['algorithm'])
        if key in dmap or row['algorithm'] not in ('greedy', 'oracle'):
            raise ValueError('Duplicate/invalid deterministic record')
        dmap[key] = row
    for group in groups:
        if (*group, 'greedy') not in dmap:
            raise ValueError('No greedy baseline for group')
    return groups, smap, dmap, runs, summary


def build_comparisons(groups: dict, dmap: dict, *, bootstrap: int, seed: int) -> list[dict]:
    output = []
    for ordinal, group in enumerate(sorted(groups)):
        method_rows = groups[group]
        seeds = sorted(method_rows['GA'])
        for metric in METRICS:
            for comp_idx, (a, b) in enumerate(COMPARISONS + (('GA', 'greedy'),)):
                a_values = np.asarray([float(method_rows[a][s][metric]) for s in seeds])
                if b == 'greedy':
                    baseline = float(dmap[(*group, 'greedy')][metric])
                    b_values = np.full(len(seeds), baseline)
                    cost_b = int(dmap[(*group, 'greedy')]['evaluations'])
                else:
                    b_values = np.asarray([float(method_rows[b][s][metric]) for s in seeds])
                    cost_b = int(method_rows[b][seeds[0]]['evaluations'])
                diff = a_values - b_values
                stat = bootstrap_paired_differences(diff, repetitions=bootstrap,
                     seed=seed + ordinal * 100 + comp_idx * 10 + METRICS.index(metric))
                output.append({
                    'topology':group[0], 'sensors_allowed':group[1], 'paths_per_pair':group[2],
                    'metric':metric, 'method_a':a, 'method_b':b,
                    'n_seeds':len(seeds), 'mean_a':float(a_values.mean()),
                    'mean_b':float(b_values.mean()),
                    **stat,
                    'evals_per_run_a':int(method_rows[a][seeds[0]]['evaluations']),
                    'evals_method_b':cost_b,
                    'comparison_type':'fixed deterministic greedy reference' if b=='greedy' else 'same-seed stochastic pairing',
                })
    return output


def make_figure(comparisons: list[dict], dest: Path) -> None:
    selected = [r for r in comparisons if r['sensors_allowed']==2 and r['paths_per_pair']==12
                and r['metric']=='coverage' and (r['method_a'],r['method_b']) in
                (('GA','BPSO'),('GA','random_search'),('GA','greedy'))]
    if not selected:
        return
    fig, ax=plt.subplots(figsize=(9, max(4, .4*len(selected)+1)))
    labels=[]
    for idx, r in enumerate(selected):
        y=idx
        mean=100*r['mean_difference']
        lo=100*r['lower_ci']
        hi=100*r['upper_ci']
        ax.errorbar(mean, y, xerr=[[max(0,mean-lo)],[max(0,hi-mean)]], fmt='o', capsize=3)
        labels.append(f"{r['topology']}  GA − {r['method_b']}")
    ax.set_yticks(range(len(labels)), labels)
    ax.axvline(0, color='gray', linestyle='--', linewidth=1)
    ax.invert_yaxis()
    ax.set_xlabel('Mean difference in simulated weighted coverage (percentage points)')
    ax.set_title('E18: exploratory paired bootstrap intervals (k=2, route cap=12)')
    ax.grid(axis='x', alpha=.25)
    fig.tight_layout()
    fig.savefig(dest, dpi=160)
    plt.close(fig)


def run(source_root: Path, output: Path, *, bootstrap:int=4000, seed:int=180518) -> dict:
    groups, smap, dmap, runs, summaries = verify_e15(source_root)
    results = build_comparisons(groups, dmap, bootstrap=bootstrap, seed=seed)
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output/'paired_comparisons.csv', results)
    cases = [r for r in results if r['sensors_allowed']==2 and r['paths_per_pair']==12
             and r['metric']=='coverage']
    if cases:
        write_csv(output/'two_sensor_case_studies.csv', cases)
    make_figure(results, output/'paired_intervals.png')
    src=source_root/'results/E15_scenario_stress'
    metadata={
        'stage':'E18 exploratory uncertainty synthesis of previously recorded E15',
        'source_sha256':{f:sha256(src/f) for f in ('runs.csv','summary.csv','deterministic_references.csv','manifest.json')},
        'group_count':len(groups), 'total_input_runs':len(runs),
        'comparison_rows':len(results), 'seed_pairing':'within each topology/k/path-cap group',
        'bootstrap_repetitions':bootstrap, 'bootstrap_seed':seed,
        'bootstrap_confidence_level':0.95,
        'inference_note':'Exploratory percentile intervals; not corrected for multiple comparisons; same graph/simulated scenarios reused. Common seeds do not provide independent topology samples.',
        'deterministic_note':'Greedy results are constants, not repeated random runs; their original objective evaluation costs are reported separately.',
        'detector_note':'No CIC-IDS2017 labels or IDS effectiveness data used in E18.',
        'e17_note':'Actual E17 audit must be run locally against user-generated E16 results; no E17 empirical outcomes inferred here.',
    }
    (output/'manifest.json').write_text(json.dumps(metadata,indent=2),encoding='utf8')
    print(f"E18 complete: {len(groups)} configurations; {len(runs)} E15 source runs; {len(results)} exploratory comparisons")
    print('Results:', output)
    for r in cases:
        if r['method_a']=='GA' and r['method_b'] in ('BPSO','random_search','greedy'):
            print(f" {r['topology']:12} GA - {r['method_b']:<13}: "
                  f"{100*r['mean_difference']:+.2f} pp "
                  f"[{100*r['lower_ci']:+.2f}, {100*r['upper_ci']:+.2f}] exploratory 95% CI")
    return metadata


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=ROOT)
    parser.add_argument('--output-root', type=Path, default=ROOT/'results/E18_paired_uncertainty')
    parser.add_argument('--bootstrap-repetitions', type=int, default=4000)
    parser.add_argument('--seed', type=int, default=180518)
    args=parser.parse_args()
    run(args.source_root,args.output_root,bootstrap=args.bootstrap_repetitions,seed=args.seed)
