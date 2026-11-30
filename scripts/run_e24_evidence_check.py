#!/usr/bin/env python3
"""Independent E24 evidence audit: verify scenario design, exact oracle and runs."""
from __future__ import annotations
import argparse,csv,hashlib,json,math,statistics,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS
from run_e22_predeployment_risk import scenario_groups
from run_e24_distributionally_robust import REGIMES,METHODS,train_oracle,placement_scores,fitness_vector
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.minimax_risk import scenario_weights,score_vector
from sensorplacement.topology_disruption import path_digest


def rows(path):
    with path.open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))


def near(x,y,epsilon=1e-8):
    if abs(float(x)-float(y))>epsilon:raise AssertionError(f'{x} != {y}')


def audit(out=ROOT/'results/E24_distributionally_robust'):
    out=Path(out)
    meta=json.loads((out/'manifest.json').read_text(encoding='utf8'))
    for fn,digest in meta['files_sha256'].items():
        if hashlib.sha256((out/fn).read_bytes()).hexdigest()!=digest:
            raise AssertionError('Hash mismatch: '+fn)
    run=rows(out/'runs.csv');sums=rows(out/'summary.csv');oracles=rows(out/'training_oracle.csv')
    ev=rows(out/'event_catalogue.csv');probs=rows(out/'assumed_probabilities.csv')
    paired=rows(out/'paired_bootstrap.csv')
    if len(run)!=meta['run_count'] or len(run)!=len(meta['topologies'])*len(METHODS)*meta['runs_per_method_topology']:
        raise AssertionError('Invalid run count')
    if len({(r['topology'],r['method'],r['seed']) for r in run})!=len(run):raise AssertionError('Duplicate runs')
    if sum(int(r['optimization_scenario_calls']) for r in run)!=meta['optimization_scenario_calls']:
        raise AssertionError('Raw evaluation count mismatch')
    for ti,info in enumerate(meta['topologies']):
        name=info['topology'];source=ROOT/'data/topologies'/f'{name}_derived.json'
        if hashlib.sha256(source.read_bytes()).hexdigest()!=info['source_sha256']:
            raise AssertionError('Changed source topology')
        graph,_=load_topology(source);spec=SCENARIOS[name]
        base=build_scenario(graph,lookup_nodes(graph,spec['entries']),lookup_nodes(graph,spec['targets']),
                            spec['k'],meta['paths_per_pair'])
        tg,hg=scenario_groups(graph,base,paths_per_pair=meta['paths_per_pair'],event_seed=meta['event_seed']+ti)
        train=tuple(x[2] for x in tg);hold=tuple(x[2] for x in hg)
        tw={r:scenario_weights(tg,r,split='train') for r in ('uniform','bridge_focus')}
        hw={r:scenario_weights(hg,r,split='holdout') for r in ('uniform','route_focus','partition_focus')}
        exact,n,oracle_calls=train_oracle(train,base.eligible,base.sensor_budget,tw,limit=meta['oracle_limit'])
        for regime,(s,score) in exact.items():
            refs=[r for r in oracles if r['topology']==name and r['regime']==regime]
            if len(refs)!=1:raise AssertionError('Missing exact reference')
            ref=refs[0];near(ref['exact_training_maximum'],score)
            if tuple(ref['best_sensors'].split(';'))!=s or int(ref['exact_placements'])!=n or int(ref['oracle_scenario_coverage_calls_once_per_placement'])!=oracle_calls:
                raise AssertionError('Exact oracle reference mismatch')
        for split,group in [('train',tg),('holdout',hg)]:
            for eid,kind,sc in group:
                matches=[r for r in ev if r['topology']==name and r['split']==split and r['event_id']==eid]
                if len(matches)!=1 or matches[0]['path_sha256']!=path_digest(sc) or matches[0]['kind']!=kind:
                    raise AssertionError('Scenario event mismatch')
        for regime,weights in tw.items():
            found=[r for r in probs if r['topology']==name and r['regime']==regime]
            if len(found)!=len(tg):raise AssertionError('Scenario weight mismatch')
            byid={r['event_id']:r for r in found}
            for (eid,_,_),weight in zip(tg,weights):near(byid[eid]['assumed_probability'],weight)
        subset=[r for r in run if r['topology']==name]
        keyed={ (r['method'],int(r['seed'])):r for r in subset}
        for method in METHODS:
            selected=[r for r in subset if r['method']==method]
            seeds=set(int(r['seed']) for r in selected)
            if seeds!=set(range(meta['seed_start'],meta['seed_start']+meta['runs_per_method_topology'])):
                raise AssertionError('Seed mismatch')
            for r in selected:
                sensors=tuple(r['sensors'].split(';'))
                if len(set(sensors))!=base.sensor_budget or not set(sensors)<=set(base.eligible):
                    raise AssertionError('Infeasible placement')
                nominal=method.endswith('_nominal_costmatched')
                expected_fit=meta['candidate_budget']*(len(train) if nominal else 1)
                if int(r['candidate_evaluations'])!=expected_fit or int(r['optimization_scenario_calls'])!=meta['candidate_budget']*len(train):
                    raise AssertionError('Unequal raw scenario evaluation budgets')
                vals=placement_scores(train,sensors)
                tr=coverage(base,sensors) if nominal else fitness_vector(vals,tw,method.split('_',1)[1])
                near(r['training_objective'],tr)
                if not nominal and tr>exact[method.split('_',1)[1]][1]+1e-9:
                    raise AssertionError('Training score exceeds exact oracle')
                near(r['nominal_coverage'],coverage(base,sensors))
                hvals=placement_scores(hold,sensors)
                near(r['holdout_minimum'],min(hvals))
                for regime in hw:
                    near(r['holdout_'+regime],score_vector(hvals,hw[regime]).weighted)
        for s in (s for s in sums if s['topology']==name):
            vals=[float(r[s['metric']]) for r in subset if r['method']==s['method']]
            if len(vals)!=int(s['runs']):raise AssertionError('Summary row count mismatch')
            near(s['mean'],statistics.mean(vals));near(s['std'],statistics.stdev(vals))
        for r in (r for r in paired if r['topology']==name):
            diff=[float(keyed[r['left'],seed][r['metric']])-float(keyed[r['right'],seed][r['metric']])
                  for seed in range(meta['seed_start'],meta['seed_start']+meta['runs_per_method_topology'])]
            near(r['mean_difference'],statistics.mean(diff))
            if float(r['bootstrap_low'])>float(r['bootstrap_high']):raise AssertionError('Invalid bootstrap bounds')
    return {'status':'PASS','topologies':len(meta['topologies']),'runs':len(run),
            'optimization_scenario_calls':meta['optimization_scenario_calls'],
            'training_oracles':len(oracles),'summaries':len(sums),'paired_comparisons':len(paired),
            'scenario_records':len(ev)}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-root',type=Path,default=ROOT/'results/E24_distributionally_robust')
    args=parser.parse_args()
    print(json.dumps(audit(args.output_root),indent=2))
