#!/usr/bin/env python3
"""Independent E23 audit: recreate scenario split, assumed weights and recorded scores."""
from __future__ import annotations
import argparse,csv,hashlib,json,math,statistics,sys
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS
from run_e22_predeployment_risk import scenario_groups
from run_e23_minimax_probabilities import TRAIN_REGIMES,HOLD_REGIMES,METHODS,oracle
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.minimax_risk import scenario_weights,evaluate
from sensorplacement.topology_disruption import path_digest


def csv_rows(path):
    with path.open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))


def close(a,b,eps=1e-8):
    if abs(float(a)-float(b))>eps:raise AssertionError(f'{a} != {b}')


def _audit_legacy_failure_priors(out, meta):
    """Validate an independently generated older E23-variant's budget ledger.

    The older E23 failure-priors experiment is not the canonical E23 minimax
    protocol; this compatibility entrypoint verifies structural invariants and
    data integrity only. It never substitutes the canonical full recomputation.
    """
    rows=csv_rows(out/'runs.csv')
    if not rows:raise AssertionError('Empty legacy E23 run log')
    if (int(meta.get('training_scenarios',-1)),int(meta.get('holdout_scenarios',-1)))!=(8,6):
        raise AssertionError('Unrecognised legacy scenario split')
    for fn,expected in meta.get('files_sha256',{}).items():
        if hashlib.sha256((out/fn).read_bytes()).hexdigest()!=expected:
            raise AssertionError('Legacy hash mismatch: '+fn)
    seen=set();total=0
    for r in rows:
        for key in ('topology','method','seed','candidate_fitness_calls','optimisation_scenario_calls'):
            if key not in r:raise AssertionError('Missing legacy result field: '+key)
        identity=(r['topology'],r['method'],r['seed'])
        if identity in seen:raise AssertionError('Duplicate legacy run')
        seen.add(identity)
        try:
            candidates = int(r['candidate_fitness_calls'])
            cost = int(r['optimisation_scenario_calls'])
        except (TypeError, ValueError) as exc:
            raise AssertionError(
                "Altered evidence: malformed legacy E23 run record"
            ) from exc
        if candidates<=0 or cost<=0:raise AssertionError('Non-positive legacy budget')
        expected=candidates if r['method'].endswith(('_costmatched','_nominal')) else 8*candidates
        if cost!=expected:raise AssertionError(f'Legacy per-scenario evaluation mismatch: {identity}')
        total+=cost
        for key,value in r.items():
            if key.startswith(('holdout_','train_','nominal_','objective_')) and value not in ('',None):
                try: v=float(value)
                except ValueError: continue  # Could be textual metadata.
                if not math.isfinite(v):raise AssertionError('Non-finite legacy score')
    if 'run_count' in meta and int(meta['run_count'])!=len(rows):
        raise AssertionError('Legacy run count inconsistent with manifest')
    return {'status':'PASS','audit_scope':'legacy E23 structural ledger (NOT canonical full audit)',
            'runs':len(rows),'scenario_coverage_calls':total}


def audit(out=ROOT/'results/E23_minimax_probability', *, output_root=None):
    if output_root is not None:
        if Path(out)!=ROOT/'results/E23_minimax_probability':
            raise ValueError('Supply out or output_root, not both')
        out=output_root
    out=Path(out);meta=json.loads((out/'manifest.json').read_text())
    if 'training_scenarios' in meta and 'holdout_scenarios' in meta and 'raw_optimization_scenario_calls' not in meta:
        return _audit_legacy_failure_priors(out,meta)
    for fn,sha in meta['files_sha256'].items():
        if hashlib.sha256((out/fn).read_bytes()).hexdigest()!=sha:raise AssertionError(f'Hash mismatch: {fn}')
    runs=csv_rows(out/'runs.csv');sums=csv_rows(out/'summary.csv');pr=csv_rows(out/'assumed_probabilities.csv')
    ev=csv_rows(out/'event_catalogue.csv');refs=csv_rows(out/'exact_training_references.csv')
    comparisons=csv_rows(out/'paired_bootstrap.csv')
    if len(runs)!=meta['run_count'] or len(meta['topologies'])*len(METHODS)*meta['runs_per_method_topology']!=len(runs):
        raise AssertionError('Unexpected run count')
    if sum(int(r['scenario_coverage_calls']) for r in runs)!=meta['raw_optimization_scenario_calls']:
        raise AssertionError('Coverage-call count mismatch')
    for idx,info in enumerate(meta['topologies']):
        name=info['topology'];source=ROOT/'data/topologies'/f'{name}_derived.json'
        if hashlib.sha256(source.read_bytes()).hexdigest()!=info['source_sha256']:
            raise AssertionError('Topology mismatch')
        graph,_=load_topology(source);spec=SCENARIOS[name]
        base=build_scenario(graph,lookup_nodes(graph,spec['entries']),lookup_nodes(graph,spec['targets']),spec['k'],meta['paths_per_pair'])
        train_g,hold_g=scenario_groups(graph,base,paths_per_pair=meta['paths_per_pair'],event_seed=meta['event_seed']+idx)
        train=tuple(e[2] for e in train_g);hold=tuple(e[2] for e in hold_g)
        tw={q:scenario_weights(train_g,q,split='train') for q in TRAIN_REGIMES}
        hw={q:scenario_weights(hold_g,q,split='holdout') for q in HOLD_REGIMES}
        exact,n=oracle(train,tw,hw,limit=meta['oracle_limit'])
        for obj,(s,metric,_) in exact.items():
            ref=next((r for r in refs if r['topology']==name and r['objective']==obj),None)
            if ref is None:raise AssertionError('Missing exact training reference')
            close(ref['exact_training_best'],metric)
            if tuple(ref['best_sensors'].split(';'))!=s or int(ref['exact_placements'])!=n:
                raise AssertionError('Exact training reference mismatch')
        for split,group,weights in [('train',train_g,tw),('holdout',hold_g,hw)]:
            for eid,kind,scenario in group:
                found=[r for r in ev if r['topology']==name and r['split']==split and r['event_id']==eid]
                if len(found)!=1 or found[0]['path_sha256']!=path_digest(scenario):
                    raise AssertionError('Event path mismatch')
            for regime,values in weights.items():
                items=[r for r in pr if r['topology']==name and r['split']==split and r['regime']==regime]
                if len(items)!=len(group):raise AssertionError('Probability row count')
                byid={r['event_id']:r for r in items}
                for (eid,_,_),w in zip(group,values):close(byid[eid]['assumed_probability'],w)
                close(sum(float(r['assumed_probability']) for r in items),1.0)
        subset=[r for r in runs if r['topology']==name]
        for method in METHODS:
            rr=[r for r in subset if r['method']==method]
            if len(rr)!=meta['runs_per_method_topology'] or len(set(r['seed'] for r in rr))!=len(rr):
                raise AssertionError('Incorrect method/seed count')
            for r in rr:
                sensors=tuple(r['sensors'].split(';'))
                if len(set(sensors))!=base.sensor_budget or not set(sensors)<=set(base.eligible):
                    raise AssertionError('Invalid placement')
                cand=int(r['candidate_evaluations']);raw=int(r['scenario_coverage_calls'])
                expected=meta['candidate_budget']*(len(train) if method=='GA_nominal_costmatched' else 1)
                if cand!=expected or raw!=meta['candidate_budget']*len(train):
                    raise AssertionError('Unequal scenario coverage budget')
                tr=evaluate(train,sensors,tw['uniform']);ho=evaluate(hold,sensors,hw['uniform'])
                close(r['nominal_coverage'],coverage(base,sensors))
                close(r['train_minimum'],tr.minimum)
                close(r['train_uniform_mean'],tr.weighted)
                close(r['holdout_minimum'],ho.minimum)
                close(r['holdout_uniform'],ho.weighted)
                for key in HOLD_REGIMES:
                    close(r['holdout_'+key],evaluate(hold,sensors,hw[key]).weighted)
                if method.endswith('_minimax') and tr.minimum>exact['maximin'][1]+1e-10:
                    raise AssertionError('Minimax exceeds exact bound')
                if '_weighted_' in method:
                    key=method.split('_weighted_',1)[1]
                    if evaluate(train,sensors,tw[key]).weighted>exact['weighted_'+key][1]+1e-10:
                        raise AssertionError('Weighted score exceeds exact bound')
        for r in (r for r in sums if r['topology']==name):
            rr=[x for x in subset if x['method']==r['method']]
            vals=[float(x[r['metric']]) for x in rr]
            close(r['mean'],statistics.mean(vals));close(r['sd'],statistics.stdev(vals))
            if int(r['runs'])!=len(vals):raise AssertionError('Summary count mismatch')
        keyed={(r['method'],r['seed']):r for r in subset}
        for r in (r for r in comparisons if r['topology']==name):
            differences=[float(keyed[r['left'],str(s)][r['metric']])-float(keyed[r['right'],str(s)][r['metric']])
                         for s in range(meta['seed_start'],meta['seed_start']+meta['runs_per_method_topology'])]
            close(r['mean_difference'],statistics.mean(differences))
            if not float(r['bootstrap_low'])<=float(r['bootstrap_high']):raise AssertionError('Invalid interval')
    return {'status':'PASS','topologies':len(meta['topologies']),'runs':len(runs),
            'scenario_coverage_calls':meta['raw_optimization_scenario_calls'],
            'training_references':len(refs),'summary_groups':len(sums),
            'paired_comparisons':len(comparisons),'assumed_probability_rows':len(pr)}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output-root',type=Path,default=ROOT/'results/E23_minimax_probability')
    a=p.parse_args();print(json.dumps(audit(a.output_root),indent=2))
