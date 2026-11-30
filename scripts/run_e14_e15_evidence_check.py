#!/usr/bin/env python3
"""E14/E15 post-run integrity checks; no claim of real-world field validation."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import sys
import statistics
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def file_sha256(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()


def csvrows(p):
    with p.open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))


def check_e14(root:Path):
    folder=root/'results/E14_detector_diagnostic'
    f=folder/'manifest.json'
    if not f.is_file():
        return 'PENDING','Run E14 with genuine Monday/Tuesday CIC-IDS2017 CSVs; synthetic unit tests are not empirical results.'
    try:
        data=json.loads(f.read_text('utf8'))
        train=Path(data['train_file']);test=Path(data['test_file'])
        if not train.is_file() or not test.is_file():
            return 'PENDING','E14 source files not available to recheck hashes'
        if file_sha256(train)!=data['train_sha256'] or file_sha256(test)!=data['test_sha256']:
            return 'FAIL','E14 recorded source SHA-256 does not match available files'
        if data['not_sensor_placement_validation'] is not True or data['test_rows']<1000:
            return 'FAIL','E14 experiment status or test volume invalid'
        rows=csvrows(folder/'threshold_sweep.csv')
        if len(rows)!=len(data['requested_monday_fpr_levels']):return 'FAIL','E14 threshold count mismatch'
        for row in rows:
            m=int(row['tp'])+int(row['fp'])+int(row['tn'])+int(row['fn'])
            if m!=data['test_rows']:return 'FAIL','E14 confusion totals inconsistent'
        if not (folder/'recall_fpr_diagnostic.png').is_file():return 'FAIL','E14 graph missing'
        return 'PASS',f'E14 matched source hashes, {data["test_rows"]} Tuesday records and {len(rows)} prespecified thresholds. Diagnostic only, not field placement validation.'
    except (OSError,ValueError,KeyError,TypeError,ZeroDivisionError) as e:
        return 'FAIL',f'E14 evidence invalid: {e}'


def check_e15(root:Path):
    folder=root/'results/E15_scenario_stress'
    f=folder/'manifest.json'
    if not f.is_file():return 'PENDING','E15 experiment outputs missing'
    try:
        m=json.loads(f.read_text('utf8'))
        runs=csvrows(folder/'runs.csv')
        det=csvrows(folder/'deterministic_references.csv')
        summary=csvrows(folder/'summary.csv')
        if len(runs)!=m['total_stochastic_runs'] or len(runs)*m['evaluation_budget_per_stochastic_run']!=m['total_optimisation_evaluations']:
            return 'FAIL','E15 stochastic-run or objective-evaluation totals inconsistent'
        topo={x['name']:x for x in m['topologies']}
        for name,x in topo.items():
            if file_sha256(root/'data/topologies'/f'{name}_derived.json')!=x['source_sha256']:
                return 'FAIL',f'E15 topology source hash changed: {name}'
        expected={(name,k,p,alg,s) for name in topo for k in m['sensor_budgets'] for p in m['path_caps']
                  for alg in ('GA','BPSO','random_search') for s in m['seeds']}
        actual={(r['topology'],int(r['sensors_allowed']),int(r['paths_per_pair']),r['algorithm'],int(r['seed'])) for r in runs}
        if expected!=actual or len(actual)!=len(runs):return 'FAIL','E15 missing or duplicate configuration/seed/algorithm records'
        if any(int(r['evaluations'])!=m['evaluation_budget_per_stochastic_run'] for r in runs):
            return 'FAIL','E15 unequal objective evaluation budgets'
        if any(len(r['sensors'].split(';'))!=int(r['sensors_allowed']) for r in runs):
            return 'FAIL','E15 infeasible sensor count'
        dmap={(r['topology'],int(r['sensors_allowed']),int(r['paths_per_pair']),r['algorithm']):r for r in det}
        grouped=defaultdict(list)
        for r in runs:
            if not 0<=float(r['coverage'])<=1+1e-9 or not 0<=float(r['stress_coverage'])<=1+1e-9:
                return 'FAIL','E15 coverage out of bounds'
            grouped[(r['topology'],int(r['sensors_allowed']),int(r['paths_per_pair']),r['algorithm'])].append(float(r['coverage']))
        if len(summary)!=len(grouped):return 'FAIL','E15 summary row count incorrect'
        for row in summary:
            key=(row['topology'],int(row['sensors_allowed']),int(row['paths_per_pair']),row['algorithm'])
            if key not in grouped or not math.isclose(statistics.mean(grouped[key]),float(row['mean_coverage']),abs_tol=1e-10):
                return 'FAIL',f'E15 summary mean mismatch: {key}'
            g=dmap.get((*key[:3],'greedy'))
            if not g or int(g['evaluations'])!=int(row['greedy_evaluations']):return 'FAIL','E15 greedy reference missing or inconsistent'
            o=dmap.get((*key[:3],'oracle'))
            if o:
                if any(x>float(o['coverage'])+1e-9 for x in grouped[key]):return 'FAIL','E15 purported oracle lower than stochastic result'
        if not (folder/'sensitivity.png').is_file():return 'FAIL','E15 sensitivity plot missing'
        return 'PASS',f'E15 verified {len(runs)} runs, {m["total_optimisation_evaluations"]} optimisation evaluations, {len(grouped)} group summaries, source hashes and feasibility.'
    except (OSError,ValueError,KeyError,TypeError,ZeroDivisionError) as e:
        return 'FAIL',f'E15 evidence invalid: {e}'


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project-root',type=Path,default=ROOT)
    a=p.parse_args(argv)
    status1,msg1=check_e14(a.project_root)
    status2,msg2=check_e15(a.project_root)
    print(f'{status1:7s} E14: {msg1}')
    print(f'{status2:7s} E15: {msg2}')
    return int('FAIL' in (status1,status2))


if __name__=='__main__':
    raise SystemExit(main())
