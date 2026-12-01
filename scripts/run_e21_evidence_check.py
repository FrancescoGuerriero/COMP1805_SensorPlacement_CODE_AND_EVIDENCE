#!/usr/bin/env python3
"""E21 independent file, scenario, connectivity and scoring verification."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
import statistics
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.partition_failures import make_events
from sensorplacement.baselines import exhaustive_optimum,greedy_placement


def read_csv(path: Path):
    with path.open(newline='',encoding='utf8') as f:
        return list(csv.DictReader(f))


def near(x,y,tol=1e-8):
    if not math.isclose(float(x),float(y),rel_tol=0,abs_tol=tol):
        raise ValueError(f'Score mismatch: {x} != {y}')


def verify(root: Path=ROOT,out: Path | None=None):
    root=Path(root)
    out=Path(out) if out is not None else root/'results/E21_partition_cascades'
    m=json.loads((out/'manifest.json').read_text(encoding='utf8'))
    for fn,h in m['output_sha256'].items():
        if hashlib.sha256((out/fn).read_bytes()).hexdigest()!=h:
            raise ValueError(f'Output hash mismatch: {fn}')
    if not (out/'partition_recovery.png').is_file():
        raise ValueError('Missing E21 plot')
    events=read_csv(out/'events.csv')
    runs=read_csv(out/'runs.csv')
    summary=read_csv(out/'summary.csv')
    refs=read_csv(out/'deterministic_references.csv')
    originals=read_csv(out/'original_references.csv')
    paired=read_csv(out/'paired_bootstrap.csv')
    if len(events)!=m['total_events'] or len(runs)!=m['post_event_stochastic_runs']:
        raise ValueError('E21 run/event counts do not match manifest')
    if len(originals)!=len(m['topologies']):
        raise ValueError('E21 original topology references missing')
    if len(refs)!=len(events):
        raise ValueError('E21 deterministic reference count mismatch')
    if len(runs)*m['evaluations'] + m['unique_original_stochastic_runs']*m['evaluations']!=m['total_stochastic_fitness_evaluations']:
        raise ValueError('E21 fitness budget totals mismatch')
    if len(runs)!=m['total_events']*m['runs']*3:
        raise ValueError('Each event must have GA/BPSO/random results for each seed')
    observed=set(); event_index={}; scenarios={}
    for tm in m['topologies']:
        topo=tm['topology'];src=root/tm['source_file']
        if hashlib.sha256(src.read_bytes()).hexdigest()!=tm['source_sha256']:
            raise ValueError('Topology source hash mismatch: '+topo)
        g,_=load_topology(src)
        spec=SCENARIOS[topo]
        original=build_scenario(g,lookup_nodes(g,spec['entries']),lookup_nodes(g,spec['targets']),
                                spec['k'],m['paths_per_pair'])
        if g.number_of_nodes()!=tm['nodes'] or g.number_of_edges()!=tm['edges']:
            raise ValueError('Source graph shape mismatch')
        pre=exhaustive_optimum(original,max_combinations=m['oracle_limit'])
        pre_greedy,_=greedy_placement(original)
        r0=next((r for r in originals if r['topology']==topo),None)
        if r0 is None:raise ValueError('Missing original reference')
        near(r0['oracle_original_demand'],pre.weighted_coverage)
        near(r0['greedy_original_demand'],pre_greedy.weighted_coverage)
        expected=make_events(g,original,paths_per_pair=m['paths_per_pair'],
                             bridge_count=m['bridge_count'],cascade_pairs=m['cascade_pairs'],
                             triple_count=m['triple_count'])
        for event in expected:
            key=(topo,event.event_id)
            er=next((r for r in events if (r['topology'],r['event_id'])==key),None)
            if er is None:raise ValueError('Missing reconstructed disruption event')
            if json.loads(er['removed_links_json']) != [list(x) for x in event.removed_links]:
                raise ValueError('Event edge sequence mismatch')
            if er['path_sha256']!=event.path_sha256:
                raise ValueError('Event route digest mismatch')
            if json.loads(er['reached_pairs_each_step_json']) != list(event.reachability_after_each_link):
                raise ValueError('Event connectivity path mismatch')
            if json.loads(er['component_counts_each_step_json']) != list(event.components_after_each_link):
                raise ValueError('Event component progression mismatch')
            if int(er['reachable_pairs'])!=event.reachable_pairs or int(er['component_count'])!=event.components:
                raise ValueError('Event connectivity counts mismatch')
            near(er['reachable_demand_fraction'],event.reachability)
            # Important: global weight mass must be reachable/ORIGINAL pairs, not 1.
            near(sum(p.weight for p in event.scenario.paths),event.reachability)
            exact=exhaustive_optimum(event.scenario,max_combinations=m['oracle_limit'])
            greedy,_=greedy_placement(event.scenario)
            near(er['oracle_monitored_demand'],exact.weighted_coverage)
            if int(er['oracle_placements_checked'])!=exact.evaluations:
                raise ValueError('Oracle evaluation count mismatch')
            if exact.weighted_coverage>event.reachability+1e-8:
                raise ValueError('Coverage impossible above reachable demand')
            dr=next((r for r in refs if (r['topology'],r['event_id'])==key),None)
            if dr is None:raise ValueError('Missing greedy reference')
            near(dr['post_event_greedy'],greedy.weighted_coverage)
            near(dr['pre_event_greedy_after_cut'],coverage(event.scenario,pre_greedy.sensors))
            observed.add(key);event_index[key]=er;scenarios[key]=event.scenario
    if len(observed)!=len(events):raise ValueError('Additional unverified event rows')
    expected_keys=set()
    buckets=defaultdict(list)
    methods=('GA','BPSO','random_search')
    for r in runs:
        key=(r['topology'],r['event_id'])
        if key not in event_index:raise ValueError('Run references unknown event')
        if r['algorithm'] not in methods:raise ValueError('Unexpected method')
        seed=int(r['seed'])
        if not m['seed_start']<=seed<m['seed_start']+m['runs']:
            raise ValueError('Unexpected optimizer seed')
        runkey=(r['topology'],r['event_id'],r['algorithm'],seed)
        if runkey in expected_keys:raise ValueError('Repeated event/method/seed')
        expected_keys.add(runkey)
        scenario=scenarios[key]
        frozen=tuple(r['original_sensors'].split('|'))
        restart=tuple(r['restarted_sensors'].split('|'))
        if len(frozen)!=scenario.sensor_budget or len(restart)!=scenario.sensor_budget:
            raise ValueError('Invalid placement length')
        fscore=coverage(scenario,frozen)
        ascore=coverage(scenario,restart)
        reach=float(r['reachable_demand'])
        near(reach,event_index[key]['reachable_demand_fraction'])
        near(r['unreachable_demand'],1-reach)
        near(r['frozen_monitored_demand'],fscore)
        near(r['restart_monitored_demand'],ascore)
        near(r['safe_monitored_demand'],max(fscore,ascore))
        near(r['frozen_given_reachable'],fscore/reach if reach else 0)
        near(r['safe_given_reachable'],max(fscore,ascore)/reach if reach else 0)
        near(r['reachable_but_unmonitored_safe'],reach-max(fscore,ascore))
        near(r['safe_gain'],max(fscore,ascore)-fscore)
        near(r['restart_gain'],ascore-fscore)
        near(r['oracle_gap_safe'],float(r['oracle_monitored_demand'])-max(fscore,ascore))
        if (int(r['additional_restart_optimisation_evaluations'])!=m['evaluations'] or
            int(r['initial_optimisation_evaluations'])!=m['evaluations'] or
            int(r['frozen_post_event_evaluations'])!=0 or
            int(r['incumbent_assessment_evaluations'])!=1):
            raise ValueError('Evaluation cost mismatch')
        if float(r['safe_gain']) < -1e-9 or ascore>reach+1e-9:
            raise ValueError('Invalid safeguard or connectivity limit')
        buckets[(r['topology'],r['event_type'],r['algorithm'])].append(r)
    if len(buckets)!=len(summary) or len(paired)!=len(summary):
        raise ValueError('Summary group count mismatch')
    for row in summary:
        key=(row['topology'],row['event_type'],row['algorithm'])
        items=buckets.get(key)
        if not items:raise ValueError('Unexpected summary group')
        for outkey,runkey in [
            ('mean_reachable_demand','reachable_demand'),
            ('mean_unreachable_demand','unreachable_demand'),
            ('mean_frozen_monitored_demand','frozen_monitored_demand'),
            ('mean_restarted_monitored_demand','restart_monitored_demand'),
            ('mean_safe_monitored_demand','safe_monitored_demand'),
            ('mean_oracle_demand','oracle_monitored_demand'),
            ('mean_safe_oracle_gap','oracle_gap_safe')]:
            near(row[outkey],statistics.mean(float(r[runkey]) for r in items))
        if int(row['seeds'])!=m['runs']:
            raise ValueError('Wrong seed count')
    return {'status':'PASS','topologies':len(m['topologies']),'events':len(events),
            'post_event_runs':len(runs),'total_fitness_evaluations':m['total_stochastic_fitness_evaluations'],
            'summary_groups':len(summary),
            'limitation':'Synthetic selected cuts; historic topology edges only; no physical-network measurements'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-root',type=Path,default=ROOT/'results/E21_partition_cascades')
    a=p.parse_args()
    result=verify(ROOT,a.output_root)
    for k,v in result.items():print(f'{k}: {v}')

if __name__=='__main__':main()
