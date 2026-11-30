#!/usr/bin/env python3
"""E22 independent validation of archived results against scenario definitions.

Does not make claims about observed failure probabilities or real IDS efficacy.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,statistics,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS
from run_e22_predeployment_risk import scenario_groups
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.topology_disruption import path_digest
from sensorplacement.risk_placement import risk_metrics,exact_risk_optimum


def read_csv(path):
    with path.open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))


def assert_close(a,b,*,tol=1e-9):
    if abs(float(a)-float(b))>tol:raise AssertionError(f'Metric mismatch: {a} vs {b}')


def audit(root=ROOT,out=None):
    root=Path(root);out=Path(out or root/'results/E22_predeployment_risk')
    meta=json.loads((out/'manifest.json').read_text(encoding='utf8'))
    for filename,expected in meta['output_sha256'].items():
        if hashlib.sha256((out/filename).read_bytes()).hexdigest()!=expected:
            raise AssertionError(f'Altered E22 evidence: {filename}')
    runs=read_csv(out/'runs.csv');summaries=read_csv(out/'summary.csv')
    events=read_csv(out/'event_catalogue.csv');oracles=read_csv(out/'oracle_references.csv')
    pairs=read_csv(out/'paired_bootstrap.csv')
    expected_methods=set(meta['methods']);seeds=set(range(meta['seed_start'],meta['seed_start']+meta['runs_per_method_per_topology']))
    if len(runs)!=meta['run_count'] or len(summaries)!=len(meta['topologies'])*len(expected_methods):
        raise AssertionError('Wrong number of stochastic runs or summary groups')
    if sum(int(r['optimisation_scenario_coverage_calls']) for r in runs)!=meta['optimization_scenario_calls']:
        raise AssertionError('Scenario coverage budget mismatch')
    byrun={}
    for index,t in enumerate(meta['topologies']):
        name=t['topology'];src=root/'data/topologies'/f'{name}_derived.json'
        if hashlib.sha256(src.read_bytes()).hexdigest()!=t['source_sha256']:
            raise AssertionError(f'Topology changed: {name}')
        graph,_=load_topology(src);spec=SCENARIOS[name]
        base=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                            lookup_nodes(graph,spec['targets']),spec['k'],meta['paths_per_pair'])
        train_group,holdout_group=scenario_groups(graph,base,paths_per_pair=meta['paths_per_pair'],
                                                  event_seed=meta['event_seed']+index)
        train=tuple(c[2] for c in train_group);holdout=tuple(c[2] for c in holdout_group)
        local_events=[r for r in events if r['topology']==name]
        expected_events={(split,eid):(typ,path_digest(sc)) for split,group in
                         [('train',train_group),('holdout',holdout_group)]
                         for eid,typ,sc in group}
        if len(local_events)!=14 or len(expected_events)!=14:raise AssertionError('Missing risk scenario events')
        for row in local_events:
            key=(row['split'],row['event_id'])
            if key not in expected_events or (row['event_type'],row['path_sha256'])!=expected_events[key]:
                raise AssertionError(f'Changed scenario definition: {name}/{key}')
        nominated=[r for r in runs if r['topology']==name]
        if len(nominated)!=len(expected_methods)*len(seeds):raise AssertionError('Missing method/seed records')
        if {(r['method'],int(r['seed'])) for r in nominated}!={(m,s) for m in expected_methods for s in seeds}:
            raise AssertionError('Duplicate or missing method/seed records')
        exact_train,tm,n=exact_risk_optimum(train,max_combinations=5000)
        exact_holdout,hm,_=exact_risk_optimum(holdout,max_combinations=5000)
        ref=[r for r in oracles if r['topology']==name]
        if len(ref)!=1:raise AssertionError('Missing reference')
        assert_close(ref[0]['train_risk_oracle'],tm.objective)
        assert_close(ref[0]['holdout_risk_oracle_RETROSPECTIVE'],hm.objective)
        if int(ref[0]['placements_exhaustively_checked'])!=n:raise AssertionError('Wrong exhaustive count')
        for row in nominated:
            sensors=tuple(row['sensors'].split(';'));method=row['method'];seed=int(row['seed'])
            if len(sensors)!=base.sensor_budget or not set(sensors)<=set(base.eligible):
                raise AssertionError('Infeasible placement')
            candidate=int(row['objective_candidate_evaluations'])
            scenario_calls=int(row['optimisation_scenario_coverage_calls'])
            if method.endswith('_costmatched'):
                if candidate!=meta['nominal_costmatched_budget']:raise AssertionError('Wrong cost-matched budget')
            elif candidate!=meta['algorithmic_budget']:raise AssertionError('Wrong candidate budget')
            if scenario_calls!=candidate*(len(train) if method.endswith('_risk') else 1):
                raise AssertionError('Improper raw coverage cost accounting')
            tm_row=risk_metrics(train,sensors);hm_row=risk_metrics(holdout,sensors)
            for col,value in [('nominal_coverage',coverage(base,sensors)),
                              ('train_risk_objective',tm_row.objective),
                              ('holdout_risk_objective',hm_row.objective),
                              ('train_mean',tm_row.mean_coverage),
                              ('train_lower_quartile',tm_row.lower_tail_coverage),
                              ('train_worst',tm_row.worst_coverage),
                              ('holdout_mean',hm_row.mean_coverage),
                              ('holdout_lower_quartile',hm_row.lower_tail_coverage),
                              ('holdout_worst',hm_row.worst_coverage),
                              ('holdout_regret_to_lookahead_oracle',hm.objective-hm_row.objective)]:
                assert_close(row[col],value)
            if tm_row.objective>tm.objective+1e-10 or hm_row.objective>hm.objective+1e-10:
                raise AssertionError('Score exceeds exhaustive oracle')
            byrun[name,method,seed]=row
        for row in (r for r in summaries if r['topology']==name):
            scores=[float(byrun[name,row['method'],seed]['holdout_risk_objective']) for seed in seeds]
            assert_close(row['mean_holdout_risk'],statistics.mean(scores))
            assert_close(row['sd_holdout_risk'],statistics.stdev(scores))
        for row in (r for r in pairs if r['topology']==name):
            diffs=[float(byrun[name,row['left'],seed]['holdout_risk_objective'])-
                   float(byrun[name,row['right'],seed]['holdout_risk_objective']) for seed in seeds]
            assert_close(row['mean_difference'],statistics.mean(diffs))
            if not float(row['bootstrap_95_low'])<=float(row['bootstrap_95_high']):
                raise AssertionError('Invalid bootstrap interval bounds')
    return {'status':'PASS','topologies':len(meta['topologies']),
            'events':len(events),'stochastic_runs':len(runs),'scenario_coverage_calls':meta['optimization_scenario_calls'],
            'summary_groups':len(summaries),'paired_comparisons':len(pairs)}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root',type=Path,default=ROOT/'results/E22_predeployment_risk')
    args=parser.parse_args()
    print(json.dumps(audit(out=args.output_root),indent=2))
