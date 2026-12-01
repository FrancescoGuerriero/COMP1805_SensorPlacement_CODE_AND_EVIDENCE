#!/usr/bin/env python3
"""E19 output integrity and independent recomputation; no field-security claims."""
from __future__ import annotations
import argparse, csv, hashlib, json, math, sys
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario
from sensorplacement.multiobjective import (ParetoEvaluator,ParetoPoint,exhaustive_pareto,
    hypervolume,front_coverage,equivalent,dominates,verify_against_original)


def readcsv(path):
    with path.open(newline='',encoding='utf8') as f:
        return list(csv.DictReader(f))


def close(a,b, tolerance=1e-9):
    if not math.isfinite(float(a)) or not math.isfinite(float(b)) or abs(float(a)-float(b))>tolerance:
        raise ValueError(f'Numeric inconsistency: {a} versus {b}')


def verify(root:Path=ROOT,out:Path|None=None):
    out=out or root/'results/E19_multiobjective'
    manifest=json.loads((out/'manifest.json').read_text(encoding='utf8'))
    for fname,expected in manifest['outputs_sha256'].items():
        actual=hashlib.sha256((out/fname).read_bytes()).hexdigest()
        if actual!=expected:raise ValueError(f'E19 output hash mismatch: {fname}')
    oracle_rows=readcsv(out/'oracle_front.csv')
    run_rows=readcsv(out/'runs.csv')
    front_rows=readcsv(out/'observed_fronts.csv')
    summaries=readcsv(out/'summary.csv')
    intervals=readcsv(out/'paired_bootstrap.csv')
    oracles=readcsv(out/'oracle_summary.csv')
    expected_runs=len(manifest['scenario_topologies'])*len(manifest['budgets'])*2*manifest['runs_per_group']
    if len(run_rows)!=expected_runs or len(run_rows)!=manifest['stochastic_runs']:
        raise ValueError('Run-count mismatch')
    if sum(int(r['evaluations']) for r in run_rows)!=manifest['stochastic_candidate_evaluations']:
        raise ValueError('Candidate budget mismatch')
    if sum(int(r['coverage_subcalculations']) for r in run_rows)!=manifest['stochastic_coverage_subcalculations']:
        raise ValueError('Coverage subcalculation mismatch')
    by_front=defaultdict(list)
    for row in front_rows:
        p=ParetoPoint(tuple(row['sensors'].split(';')),float(row['nominal']),
                      float(row['worst_failure']),int(row['sensor_count']))
        by_front[(row['topology'],row['budget'],row['algorithm'],row['seed'])].append(p)
    unique=set()
    for row in run_rows:
        key=(row['topology'],row['budget'],row['algorithm'],row['seed'])
        if key in unique:raise ValueError('Duplicate run key')
        unique.add(key)
        if int(row['seed']) not in manifest['seeds'] or int(row['budget']) not in manifest['budgets']:
            raise ValueError('Unknown seed or evaluation budget')
        if int(row['evaluations'])!=int(row['budget']):raise ValueError('Not equal budget')
        if row['algorithm'] not in ('NSGA2','random_search'):raise ValueError('Unknown algorithm')
        if len(by_front[key])!=int(row['front_points']):raise ValueError('Front cardinality mismatch')
        close(hypervolume(by_front[key],manifest['max_sensors']), row['hypervolume'])
        close(float(row['hypervolume'])/float(row['oracle_hypervolume']), row['hypervolume_ratio'])
        if float(row['hypervolume_ratio'])>1+1e-9:raise ValueError('Hypervolume exceeds oracle')
    expected_keys={(topo['topology'],str(budget),alg,str(seed))
                   for topo in manifest['scenario_topologies'] for budget in manifest['budgets']
                   for alg in ('NSGA2','random_search') for seed in manifest['seeds']}
    if unique!=expected_keys or set(by_front)!=expected_keys:
        raise ValueError('Incomplete run matrix')
    for topo in manifest['scenario_topologies']:
        name=topo['topology']; src=root/topo['source_file']
        if hashlib.sha256(src.read_bytes()).hexdigest()!=topo['source_sha256']:
            raise ValueError('Topology source hash mismatch')
        graph,_=load_topology(src)
        spec=SCENARIOS[name]
        scenario=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                                lookup_nodes(graph,spec['targets']),
                                sensor_budget=manifest['max_sensors'],
                                max_paths_per_pair=manifest['paths_per_pair'])
        exact=exhaustive_pareto(scenario,max_sensors=manifest['max_sensors'])
        observed=[ParetoPoint(tuple(r['sensors'].split(';')),float(r['nominal']),
                              float(r['worst_failure']),int(r['sensor_count']))
                  for r in oracle_rows if r['topology']==name]
        if len(observed)!=len(exact.front):raise ValueError('Exact front count mismatch')
        for p in observed:
            verify_against_original(scenario,p)
            if not any(equivalent(p,e) for e in exact.front):raise ValueError('Exact front mismatch')
        close(hypervolume(observed,manifest['max_sensors']),topo['oracle_hypervolume'])
        if exact.evaluations!=topo['oracle_evaluations']:
            raise ValueError('Oracle evaluation count mismatch')
        for row in (r for r in run_rows if r['topology']==name):
            key=(name,row['budget'],row['algorithm'],row['seed'])
            points=by_front[key]
            for p in points:
                verify_against_original(scenario,p)
                if not any(equivalent(p,e) or dominates(e,p) for e in exact.front):
                    raise ValueError('Candidate not oracle-bounded')
            close(front_coverage(points,exact.front),row['exact_front_recall'])
    for row in summaries:
        selected=[r for r in run_rows if r['topology']==row['topology'] and
                  r['algorithm']==row['algorithm'] and r['budget']==row['budget']]
        close(sum(float(r['hypervolume_ratio']) for r in selected)/len(selected),row['mean_hv_ratio'])
        if len(selected)!=int(row['runs']):raise ValueError('Summary group count mismatch')
    for row in intervals:
        pairs=[(float(a['hypervolume_ratio']),float(b['hypervolume_ratio']))
               for a in run_rows for b in run_rows
               if a['topology']==row['topology'] and b['topology']==row['topology']
               and a['budget']==row['budget'] and b['budget']==row['budget']
               and a['seed']==b['seed'] and a['algorithm']=='NSGA2' and b['algorithm']=='random_search']
        if len(pairs)!=int(row['n_pairs']):raise ValueError('Unmatched bootstrap pairs')
        close(sum(a-b for a,b in pairs)/len(pairs),row['delta_mean'])
        if not float(row['ci_low'])<=float(row['ci_high']):
            raise ValueError('Invalid confidence interval')
    return {'PASS':'Source/output hashes, exact Pareto solutions, sampled placements, hypervolume, budgets, paired means',
            'runs':len(run_rows),'oracle_evaluations':manifest['exact_candidate_evaluations'],
            'candidate_evaluations':manifest['stochastic_candidate_evaluations'],
            'scope':'simulated route coverage, NOT measured IDS field performance'}

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output-root',type=Path,default=None)
    a=ap.parse_args()
    print(json.dumps(verify(ROOT,a.output_root),indent=2))
