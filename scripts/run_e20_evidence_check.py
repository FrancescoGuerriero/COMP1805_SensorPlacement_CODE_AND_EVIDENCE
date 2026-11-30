#!/usr/bin/env python3
"""Independently verify E20 inputs, scenarios, evaluation accounting and scores."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path
from collections import defaultdict

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.topology_disruption import build_disruptions,path_digest
from sensorplacement.baselines import greedy_placement,exhaustive_optimum


def csv_rows(path):
    with path.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))


def near(a,b,tolerance=1e-9):
    if not all(math.isfinite(float(x)) for x in (a,b)) or abs(float(a)-float(b))>tolerance:
        raise ValueError(f'Expected {a} == {b} within {tolerance}')


def verify(root:Path=ROOT, out:Path|None=None):
    out=out or root/'results/E20_topology_disruption'
    manifest=json.loads((out/'manifest.json').read_text(encoding='utf8'))
    for file,digest in manifest['output_sha256'].items():
        if hashlib.sha256((out/file).read_bytes()).hexdigest()!=digest:
            raise ValueError(f'E20 output hash mismatch: {file}')
    runs=csv_rows(out/'runs.csv')
    events=csv_rows(out/'events.csv')
    summary=csv_rows(out/'summary.csv')
    deterministic=csv_rows(out/'deterministic_references.csv')
    intervals=csv_rows(out/'paired_bootstrap.csv')
    if len(events)!=manifest['number_of_event_scenarios']:
        raise ValueError('E20 scenario count mismatch')
    if len(runs)!=manifest['adaptive_optimisation_runs']:
        raise ValueError('E20 adaptive-run count mismatch')
    if len(deterministic)!=len(events):
        raise ValueError('Missing deterministic benchmarks')
    if len(runs)*manifest['evaluations_per_adaptation_run']+manifest['unique_baseline_optimisation_runs']*manifest['evaluations_per_initial_run'] != manifest['total_stochastic_objective_evaluations']:
        raise ValueError('Stochastic evaluation total mismatch')
    valid_events={}
    for ix,tm in enumerate(manifest['topologies']):
        path=root/tm['source_file']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=tm['source_sha256']:
            raise ValueError('Changed source graph')
        graph,_=load_topology(path)
        spec=SCENARIOS[tm['topology']]
        baseline=build_scenario(graph,lookup_nodes(graph,spec['entries']),lookup_nodes(graph,spec['targets']),
                                spec['k'],manifest['paths_per_pair'])
        if path_digest(baseline)!=tm['pre_event_path_sha256']:
            raise ValueError('Baseline scenario changed')
        base_exact=exhaustive_optimum(baseline, max_combinations=manifest['oracle_limit'])
        base_greedy,_=greedy_placement(baseline)
        near(base_exact.weighted_coverage,tm['pre_event_exact'])
        near(base_greedy.weighted_coverage,tm['pre_event_greedy'])
        generated=build_disruptions(graph,baseline,max_paths_per_pair=manifest['paths_per_pair'],
                                     high_usage_links=manifest['high_usage_links'],
                                     uniform_links=manifest['uniform_links'],
                                     random_seed=manifest['event_seed']+ix,
                                     route_skips=tuple(manifest['route_skips']))
        for event in generated:
            key=(tm['topology'],event.event_id)
            if key in valid_events:raise ValueError('Duplicate event')
            valid_events[key]=(baseline,event)
    supplied_events={(r['topology'],r['event_id']):r for r in events}
    if set(supplied_events)!=set(valid_events):
        raise ValueError('Event set mismatch')
    for key,erow in supplied_events.items():
        baseline,event=valid_events[key]
        if erow['event_type']!=event.event_type or erow['path_sha256']!=event.event_path_sha256:
            raise ValueError('Event content or path hash mismatch')
        exact=exhaustive_optimum(event.scenario,max_combinations=manifest['oracle_limit'])
        greedy,_=greedy_placement(event.scenario)
        near(exact.weighted_coverage,erow['oracle_coverage'])
        near(greedy.weighted_coverage,erow['greedy_coverage'])
        if exact.evaluations!=int(erow['oracle_evaluations']):raise ValueError('Incorrect exact enumeration cost')
        if greedy.evaluations!=int(erow['greedy_evaluations']):raise ValueError('Incorrect greedy cost')
        near(coverage(event.scenario,tuple(erow['static_greedy_placement'].split('|'))),erow['static_greedy_coverage'])
        near(coverage(event.scenario,tuple(erow['adaptive_greedy_placement'].split('|'))),erow['greedy_coverage'])
    expected_run_keys={(tm['topology'],ev.event_id,seed,alg)
                       for tm in manifest['topologies']
                       for ev in [v[1] for k,v in valid_events.items() if k[0]==tm['topology']]
                       for seed in range(manifest['seed_start'], manifest['seed_start']+manifest['runs_per_topology_method'])
                       for alg in ('GA','BPSO','random_search')}
    actual_run_keys=set()
    baseline_placements={}
    for row in runs:
        key=(row['topology'],row['event_id'],int(row['seed']),row['algorithm'])
        if key in actual_run_keys:raise ValueError('Repeated stochastic row')
        actual_run_keys.add(key)
        pre,event=valid_events[(row['topology'],row['event_id'])]
        b=tuple(row['baseline_sensors'].split('|'))
        t=tuple(row['adaptive_sensors'].split('|'))
        if len(b)!=pre.sensor_budget or len(t)!=pre.sensor_budget or len(set(b))!=len(b) or len(set(t))!=len(t):
            raise ValueError('Sensor feasibility violated')
        keybase=(row['topology'],row['seed'],row['algorithm'])
        if keybase in baseline_placements and baseline_placements[keybase]!=b:
            raise ValueError('Static placement changed between events')
        baseline_placements[keybase]=b
        near(coverage(pre,b),row['baseline_coverage'])
        near(coverage(event.scenario,b),row['post_static_coverage'])
        near(coverage(event.scenario,t),row['post_adaptive_coverage'])
        near(max(float(row['post_static_coverage']),float(row['post_adaptive_coverage'])),row['post_safe_coverage'])
        near(float(row['post_safe_coverage'])-float(row['post_static_coverage']),row['safe_adaptation_gain'])
        if int(row['adopt_adaptive'])!=int(float(row['post_adaptive_coverage'])>float(row['post_static_coverage'])+1e-12):
            raise ValueError('Safeguard adoption flag mismatch')
        near(float(row['post_adaptive_coverage'])-float(row['post_static_coverage']),row['adaptation_gain'])
        near(float(row['post_oracle_coverage'])-float(row['post_adaptive_coverage']),row['adaptive_oracle_gap'])
        near(float(row['post_oracle_coverage'])-float(row['post_static_coverage']),row['static_oracle_gap'])
        near(row['post_oracle_coverage'],supplied_events[(row['topology'],row['event_id'])]['oracle_coverage'])
        if (int(row['pre_event_evaluations'])!=manifest['evaluations_per_initial_run'] or
            int(row['post_adaptive_optimisation_evaluations'])!=manifest['evaluations_per_adaptation_run'] or
            int(row['post_static_optimisation_evaluations'])!=0 or
            int(row['post_safe_incumbent_assessment_evaluations'])!=1):
            raise ValueError('Unequal or misreported objective evaluations')
    if actual_run_keys!=expected_run_keys:
        raise ValueError('Incomplete seed, algorithm or disruption matrix')
    for row in summary:
        chosen=[r for r in runs if r['topology']==row['topology'] and
                r['event_type']==row['event_type'] and r['algorithm']==row['algorithm']]
        if len(chosen)!=int(row['runs'])*int(row['events']):
            raise ValueError('Incorrect group count')
        for field,source in [('mean_static_coverage','post_static_coverage'),
                             ('mean_adaptive_coverage','post_adaptive_coverage'),
                             ('mean_safe_coverage','post_safe_coverage'),
                             ('mean_safe_adaptation_gain','safe_adaptation_gain'),
                             ('mean_adopt_fraction','adopt_adaptive'),
                             ('mean_adaptation_gain','adaptation_gain'),
                             ('mean_oracle_coverage','post_oracle_coverage'),
                             ('mean_adaptive_oracle_gap','adaptive_oracle_gap')]:
            near(row[field],statistics.mean(float(x[source]) for x in chosen))
        if float(row['safe_gain_bootstrap_low'])>float(row['safe_gain_bootstrap_high']):
            raise ValueError('Inverted safe interval')
        if float(row['gain_bootstrap_low'])>float(row['gain_bootstrap_high']):
            raise ValueError('Inverted bootstrap interval')
    if len(intervals)!=len(summary):raise ValueError('Missing interval estimates')
    return {'PASS':'E20 verified source hashes, fixed event matrix, exact disrupted oracle, all recorded static/adaptive placements, objective budgets and summary means',
            'event_scenarios':len(events),'post_event_runs':len(runs),
            'stochastic_evaluations':manifest['total_stochastic_objective_evaluations'],
            'scope':'Historical graph edges + hypothetical security roles, failures and route choices; NOT measured field protection'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-root',type=Path,default=None)
    args=p.parse_args()
    print(json.dumps(verify(ROOT,args.output_root),indent=2))
