#!/usr/bin/env python3
"""Independent E25 verification from frozen topology files and experiment logs."""
from __future__ import annotations
import argparse,csv,hashlib,json,math,statistics,sys
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.ood_validation import ood_events
from sensorplacement.topology_disruption import path_digest
from run_e25_ood_validation import SPECS,METHODS,METRICS,PAIRS,risk_score,values,exact_oracle


def read(path):
    with path.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))

def equal(a,b,tol=1e-9):
    if not math.isclose(float(a),float(b),abs_tol=tol,rel_tol=tol):
        raise AssertionError(f'Mismatch: {a} versus {b}')

def audit(output_root=ROOT/'results/E25_out_of_distribution'):
    out=Path(output_root)
    meta=json.loads((out/'manifest.json').read_text(encoding='utf8'))
    for name,digest in meta['files_sha256'].items():
        if hashlib.sha256((out/name).read_bytes()).hexdigest()!=digest:raise AssertionError('Result altered: '+name)
    rows=read(out/'runs.csv');summ=read(out/'summary.csv');events=read(out/'event_catalogue.csv')
    exact=read(out/'exact_training_references.csv');pairs=read(out/'paired_bootstrap.csv')
    if len(rows)!=meta['run_count'] or len(rows)!=len(meta['topologies'])*len(METHODS)*meta['runs_per_method_per_topology']:
        raise AssertionError('Run ledger inconsistent')
    if sum(int(r['optimisation_scenario_calls']) for r in rows)!=meta['optimisation_scenario_calls']:
        raise AssertionError('Budget ledger inconsistent')
    for ti,info in enumerate(meta['topologies']):
        name=info['topology'];src=ROOT/'data/topologies'/f'{name}_derived.json'
        if hashlib.sha256(src.read_bytes()).hexdigest()!=info['source_sha256']:
            raise AssertionError('Source topology hash mismatch')
        graph,src_meta=load_topology(src)
        if src_meta['upstream_github_blob_sha']!=info['upstream_blob_sha']:
            raise AssertionError('Source upstream SHA changed')
        spec=SPECS[name]
        base=build_scenario(graph,lookup_nodes(graph,spec['entries']),lookup_nodes(graph,spec['targets']),spec['k'],meta['paths_per_pair'])
        train,test=ood_events(graph,base,seed=meta['event_seed']+ti,paths_per_pair=meta['paths_per_pair'])
        if len(train)!=6 or len(test)!=8 or len(graph)!=info['nodes'] or len(graph.edges)!=info['links']:
            raise AssertionError('Graph/event count mismatch')
        reference,count=exact_oracle(train,base,meta['oracle_limit'])
        if count!=info['placements']:raise AssertionError('Wrong exact space')
        for mode,(s,score) in reference.items():
            matches=[r for r in exact if r['topology']==name and r['mode']==mode]
            if len(matches)!=1 or tuple(matches[0]['sensors'].split(';'))!=s or int(matches[0]['exact_placements'])!=count:
                raise AssertionError('Reference optimum mismatch')
            equal(matches[0]['best_training_score'],score)
        for split,grp in [('train',train),('test',test)]:
            for event in grp:
                match=[r for r in events if r['topology']==name and r['split']==split and r['event_id']==event['event_id']]
                if len(match)!=1 or match[0]['path_sha256']!=path_digest(event['scenario']):
                    raise AssertionError('Recorded event mismatch')
                if int(match[0]['reachable_pairs'])!=event['reachable_pairs'] or int(match[0]['components'])!=event['components']:
                    raise AssertionError('Connectivity mismatch')
        group=[r for r in rows if r['topology']==name]
        seen=set()
        for r in group:
            ident=(r['method'],r['seed'])
            if ident in seen:raise AssertionError('Duplicate seed/method')
            seen.add(ident)
            chosen=tuple(r['sensors'].split(';'))
            if len(set(chosen))!=base.sensor_budget or not set(chosen)<=set(base.eligible):raise AssertionError('Invalid placement')
            n=int(r['candidate_evaluations']);cost=int(r['optimisation_scenario_calls'])
            budget=meta['candidate_budget'];train_n=len(train)
            if r['method']=='GA_nominal_costmatched':
                if (n,cost)!=(budget*train_n,budget*train_n):raise AssertionError('Cost control wrong')
            elif (n,cost)!=(budget,budget*train_n):raise AssertionError('Robust budget wrong')
            tv=values(train,chosen);hv=values(test,chosen)
            mode='r0' if r['method']=='GA_r0' else 'r1'
            fit=coverage(base,chosen) if r['method']=='GA_nominal_costmatched' else risk_score(tv,mode)
            equal(r['training_score'],fit)
            equal(r['test_minimum'],min(hv));equal(r['test_mean'],statistics.mean(hv))
            equal(r['test_bottom_quartile'],statistics.mean(sorted(hv)[:math.ceil(len(hv)/4)]))
            equal(r['test_nominal'],coverage(base,chosen));equal(r['test_adversarial_1'],risk_score(hv,'r1'))
            if r['method']=='GA_r0' and fit>reference['r0'][1]+1e-8:raise AssertionError('Training oracle violated')
            if r['method'] in ('GA_r1','BPSO_r1','random_r1') and fit>reference['r1'][1]+1e-8:raise AssertionError('Training oracle violated')
        for method in METHODS:
            sub=[r for r in group if r['method']==method]
            if len(sub)!=meta['runs_per_method_per_topology']:raise AssertionError('Missing runs')
            for metric in METRICS:
                matches=[r for r in summ if r['topology']==name and r['method']==method and r['metric']==metric]
                if len(matches)!=1:raise AssertionError('Missing summary')
                equal(matches[0]['mean'],statistics.mean(float(q[metric]) for q in sub))
                equal(matches[0]['sd'],statistics.stdev(float(q[metric]) for q in sub))
        keys={(r['method'],r['seed']):r for r in group}
        for left,right in PAIRS:
            for metric in METRICS:
                match=[p for p in pairs if p['topology']==name and p['left']==left and p['right']==right and p['metric']==metric]
                if len(match)!=1:raise AssertionError('Comparison missing')
                d=[float(keys[left,str(seed)][metric])-float(keys[right,str(seed)][metric])
                   for seed in range(meta['seed_start'],meta['seed_start']+meta['runs_per_method_per_topology'])]
                equal(match[0]['difference'],statistics.mean(d))
                if float(match[0]['ci_low'])>float(match[0]['ci_high']):raise AssertionError('Invalid CI')
    return {'status':'PASS','networks':len(meta['topologies']),'runs':len(rows),
            'optimisation_scenario_calls':meta['optimisation_scenario_calls'],
            'training_oracle_records':len(exact),'distinct_scenario_records':len(events),
            'summary_groups':len(summ),'paired_comparisons':len(pairs)}
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output-root',type=Path,default=ROOT/'results/E25_out_of_distribution')
    a=parser.parse_args();print(json.dumps(audit(a.output_root),indent=2))
