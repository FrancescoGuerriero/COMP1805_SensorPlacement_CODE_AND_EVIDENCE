#!/usr/bin/env python3
"""E25: preregistered-like new-topology, new-event OOD stress test of E24 methods.

New historical graphs: Nsfnet, Canerie and Janetbackbone; unlike E22-E24,
these were never in the optimiser's previous topology experiments. This tests
procedure transfer, not a placement trained on a different graph. Within each
new graph, 6 fixed synthetic development conditions select sensors; 8 unseen
conditions assess generalization. Held-out information never enters fitness.
"""
from __future__ import annotations
import argparse,csv,hashlib,itertools,json,math,statistics,sys
from pathlib import Path
from random import Random
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.ood_validation import ood_events
from sensorplacement.distributional_robustness import worst_case_l1
from sensorplacement.topology_disruption import path_digest
from run_e20_topology_disruption import paired_seed_bootstrap
from sensorplacement.ga import GAConfig,genetic_algorithm
from sensorplacement.bpso import BPSOConfig,binary_pso
from run_e22_predeployment_risk import write_csv

# Endpoint IDs are explicit, purely hypothetical, and not tuned to outcomes.
SPECS={
 'Nsfnet':{'entries':'0,5,8','targets':'1,3,10','k':2},
 'Canerie':{'entries':'29,9,1','targets':'22,4,16','k':2},
 'Janetbackbone':{'entries':'0,1,2','targets':'20,21,26','k':2},
}
METHODS=('GA_r0','GA_r1','BPSO_r1','random_r1','GA_nominal_costmatched')
PAIRS=(('GA_r1','GA_r0'),('GA_r1','random_r1'),('GA_r1','GA_nominal_costmatched'),('GA_r1','BPSO_r1'))
METRICS=('test_minimum','test_mean','test_bottom_quartile','test_nominal','test_adversarial_1')


def values(cases,sensors):return tuple(coverage(e['scenario'],sensors) for e in cases)
def risk_score(vals,mode):
    if mode=='r0':return statistics.mean(vals)
    if mode=='r1':return worst_case_l1(vals,[1]*len(vals),1.0)[0]
    raise ValueError(mode)


def exact_oracle(train,base,limit):
    count=math.comb(len(base.eligible),base.sensor_budget)
    if count>limit:raise ValueError(f'Exact oracle would need {count} placements')
    best={p:(None,-1.0) for p in ('r0','r1','nominal')}
    for sensors in itertools.combinations(base.eligible,base.sensor_budget):
        vs=values(train,sensors)
        for p in best:
            score=coverage(base,sensors) if p=='nominal' else risk_score(vs,p)
            old,metric=best[p]
            if score>metric+1e-12 or (abs(score-metric)<=1e-12 and (old is None or sensors<old)):
                best[p]=(sensors,score)
    return best,count


def optimize(base,train,method,seed,budget,population):
    if method=='GA_nominal_costmatched':
        n=budget*len(train);scorer=None;unit=1
    else:
        n=budget;unit=len(train)
        mode='r0' if method=='GA_r0' else 'r1'
        scorer=lambda sensors:risk_score(values(train,sensors),mode)
    if method.startswith('GA_'):
        r=genetic_algorithm(base,seed=seed,config=GAConfig(population_size=population,evaluation_budget=n),scorer=scorer).result
        sensors=r.sensors;spent=r.evaluations
    elif method=='BPSO_r1':
        r=binary_pso(base,seed=seed,config=BPSOConfig(swarm_size=population,evaluation_budget=n),scorer=scorer).result
        sensors=r.sensors;spent=r.evaluations
    elif method=='random_r1':
        rng=Random(seed);choice=None;best=-1
        for _ in range(n):
            s=tuple(sorted(rng.sample(base.eligible,base.sensor_budget)))
            score=scorer(s)
            if score>best+1e-12 or (abs(score-best)<=1e-12 and (choice is None or s<choice)):
                choice=s;best=score
        sensors=choice;spent=n
    else:raise ValueError(method)
    if spent!=n or len(sensors)!=base.sensor_budget or len(set(sensors))!=len(sensors):
        raise AssertionError('Invalid optimiser budget or sensors')
    return tuple(sensors),spent,spent*unit


def execute(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--topologies',nargs='+',choices=SPECS.keys(),default=list(SPECS))
    p.add_argument('--runs',type=int,default=15)
    p.add_argument('--evaluations',type=int,default=100)
    p.add_argument('--population-size',type=int,default=20)
    p.add_argument('--paths-per-pair',type=int,default=12)
    p.add_argument('--seed-start',type=int,default=92500)
    p.add_argument('--event-seed',type=int,default=72500)
    p.add_argument('--bootstrap',type=int,default=1000)
    p.add_argument('--oracle-limit',type=int,default=2000)
    p.add_argument('--output-root',type=Path,default=ROOT/'results/E25_out_of_distribution')
    a=p.parse_args(argv)
    if a.runs<2 or a.evaluations<a.population_size or a.population_size<3 or a.bootstrap<100 or a.paths_per_pair<1 or a.oracle_limit<1:
        raise ValueError('Invalid experiment arguments')
    if not a.topologies or len(a.topologies)!=len(set(a.topologies)):raise ValueError('Duplicate/empty topology list')
    out=a.output_root;out.mkdir(parents=True,exist_ok=True)
    runs=[];refs=[];eventrows=[];summaries=[];deltas=[];meta=[]
    for ti,name in enumerate(a.topologies):
        source=ROOT/'data/topologies'/f'{name}_derived.json';g,source_meta=load_topology(source)
        spec=SPECS[name]
        base=build_scenario(g,lookup_nodes(g,spec['entries']),lookup_nodes(g,spec['targets']),spec['k'],a.paths_per_pair)
        train,test=ood_events(g,base,seed=a.event_seed+ti,paths_per_pair=a.paths_per_pair)
        oracle,combos=exact_oracle(train,base,a.oracle_limit)
        for mode,(s,v) in oracle.items():
            refs.append({'topology':name,'mode':mode,'best_training_score':v,'sensors':';'.join(s),'exact_placements':combos})
        for split,group in [('train',train),('test',test)]:
            for e in group:
                eventrows.append({'topology':name,'split':split,'event_id':e['event_id'],'kind':e['kind'],
                                  'removed_links':';'.join('-'.join(p) for p in e['removed_links']),
                                  'path_sha256':path_digest(e['scenario']),
                                  'reachable_pairs':e['reachable_pairs'],'components':e['components'],
                                  'path_count':len(e['scenario'].paths)})
        meta.append({'topology':name,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                     'upstream_blob_sha':source_meta['upstream_github_blob_sha'],
                     'nodes':g.number_of_nodes(),'links':g.number_of_edges(),
                     'eligible':len(base.eligible),'k':base.sensor_budget,'placements':combos,
                     'train_scenarios':len(train),'test_scenarios':len(test)})
        for seed in range(a.seed_start,a.seed_start+a.runs):
            for method in METHODS:
                chosen,calls,scenario_calls=optimize(base,train,method,seed,a.evaluations,a.population_size)
                trainvals=values(train,chosen);testvals=values(test,chosen)
                if method=='GA_r0' and risk_score(trainvals,'r0')>oracle['r0'][1]+1e-10:raise AssertionError('Oracle bound GA_r0')
                if method in ('GA_r1','BPSO_r1','random_r1') and risk_score(trainvals,'r1')>oracle['r1'][1]+1e-10:raise AssertionError('Oracle bound robust')
                if method=='GA_nominal_costmatched' and coverage(base,chosen)>oracle['nominal'][1]+1e-10:raise AssertionError('Oracle bound nominal')
                n=len(testvals);ordered=sorted(testvals)
                row={'topology':name,'method':method,'seed':seed,'sensors':';'.join(chosen),
                     'candidate_evaluations':calls,'optimisation_scenario_calls':scenario_calls,
                     'training_score':coverage(base,chosen) if method=='GA_nominal_costmatched' else risk_score(trainvals,'r0' if method=='GA_r0' else 'r1'),
                     'test_minimum':min(testvals),'test_mean':statistics.mean(testvals),
                     'test_bottom_quartile':statistics.mean(ordered[:max(1,math.ceil(n/4))]),
                     'test_nominal':coverage(base,chosen),'test_adversarial_1':risk_score(testvals,'r1')}
                runs.append(row)
        subset=[r for r in runs if r['topology']==name]
        for method in METHODS:
            rr=[r for r in subset if r['method']==method]
            for metric in METRICS:
                v=[x[metric] for x in rr]
                summaries.append({'topology':name,'method':method,'metric':metric,'mean':statistics.mean(v),
                                  'sd':statistics.stdev(v),'runs':len(v),'candidate_evaluations':rr[0]['candidate_evaluations'],
                                  'scenario_calls':rr[0]['optimisation_scenario_calls']})
        by={(r['method'],r['seed']):r for r in subset}
        for left,right in PAIRS:
            for metric in METRICS:
                ds=[by[left,seed][metric]-by[right,seed][metric] for seed in range(a.seed_start,a.seed_start+a.runs)]
                m,lo,hi=paired_seed_bootstrap(ds,seed=900000+ti*3000+len(deltas),reps=a.bootstrap)
                deltas.append({'topology':name,'left':left,'right':right,'metric':metric,
                               'difference':m,'ci_low':lo,'ci_high':hi,'runs':len(ds)})
        gmean=lambda method,metric:next(x['mean'] for x in summaries if x['topology']==name and x['method']==method and x['metric']==metric)
        print(f'{name:14s}  k=2 exact={combos:4d}; heldout-min GA robust={gmean("GA_r1","test_minimum"):.3f}; nominal costmatched={gmean("GA_nominal_costmatched","test_minimum"):.3f}',flush=True)
    for fn,rows in [('runs.csv',runs),('summary.csv',summaries),('exact_training_references.csv',refs),
                    ('event_catalogue.csv',eventrows),('paired_bootstrap.csv',deltas)]:write_csv(out/fn,rows)
    fig,axes=plt.subplots(1,len(a.topologies),figsize=(14.5,4.9),sharey=True)
    axes=[axes] if len(a.topologies)==1 else list(axes)
    displayed=['GA_r0','GA_r1','BPSO_r1','random_r1','GA_nominal_costmatched']
    for ax,name in zip(axes,a.topologies):
        positions=list(range(len(displayed)))
        for shift,metric,label in [(-.18,'test_minimum','Worst case'),(.18,'test_mean','Average')]:
            vs=[next(x['mean'] for x in summaries if x['topology']==name and x['method']==method and x['metric']==metric) for method in displayed]
            ax.bar([x+shift for x in positions],vs,width=.36,label=label)
        ax.set_title(name);ax.set_xticks(positions);ax.set_xticklabels(['GA\nmean','GA\nrobust','BPSO\nrobust','Random\nrobust','GA\nnom-cost'],fontsize=8)
        ax.set_ylim(0,1.02);ax.grid(alpha=.16,axis='y')
    axes[0].set_ylabel('Weighted fraction of original simulated demand')
    axes[-1].legend(fontsize=8,loc='upper left')
    fig.suptitle('E25: Out-of-distribution network and disruption test (15 seeds per method)')
    fig.tight_layout();fig.savefig(out/'ood_generalisation.png',dpi=170,bbox_inches='tight');plt.close(fig)
    manifest={'experiment':'E25 new topology and new event external-protocol stress test',
              'topologies':meta,'runs_per_method_per_topology':a.runs,'methods':list(METHODS),
              'event_seed':a.event_seed,'seed_start':a.seed_start,'paths_per_pair':a.paths_per_pair,
              'candidate_budget':a.evaluations,'population':a.population_size,'oracle_limit':a.oracle_limit,
              'bootstrap_repetitions':a.bootstrap,'run_count':len(runs),
              'optimisation_scenario_calls':sum(r['optimisation_scenario_calls'] for r in runs),
              'training_scenarios_per_topology':6,'test_scenarios_per_topology':8,
              'separation':'No E22-E24 topologies or disruption lists used. Six fixed E25 development scenarios versus eight distinct heldout E25 scenarios per new network.',
              'limitations':'This tests algorithmic protocol portability, not cross-topology reuse of sensor nodes. Outcomes remain hypothetical; heldout network models do not prove field deployment.',
              'training_regimes':'uniform expectation (rho=0), uniform L1 robust rho=1, and nominal coverage cost-matched',
              'raw_cost_note':'Each 100-evaluation robust run scores 6 conditions; nominal costmatch scores 600 nominal candidates. Exact enumeration and heldout evaluation are excluded.',
              'files_sha256':{fn:hashlib.sha256((out/fn).read_bytes()).hexdigest() for fn in ('runs.csv','summary.csv','exact_training_references.csv','event_catalogue.csv','paired_bootstrap.csv','ood_generalisation.png')}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(f'E25 complete: {len(runs)} stochastic runs and {manifest["optimisation_scenario_calls"]:,} per-scenario optimisation evaluations',flush=True)
    return out
if __name__=='__main__':execute()
