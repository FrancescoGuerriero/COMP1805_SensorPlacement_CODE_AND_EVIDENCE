#!/usr/bin/env python3
"""E24: L1 distributionally-robust sensor placement with held-out disruption tests.

Historical topology connectivity + *simulated* threats, routes and failures.
Training six E22 scenarios; holdout eight E22 scenarios never enter fitness.
The model optimizes worst expected coverage within a finite total-variation
ball around an ASSUMED scenario probability vector. No field-risk guarantee.

The metric `optimization_scenario_calls` counts each raw per-scenario coverage
calculation. All methods use the same count; offline audit/oracle and holdout
post-selection evaluations are recorded separately.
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
from run_e07_larger_topologies import SCENARIOS
from run_e22_predeployment_risk import scenario_groups,write_csv
from run_e20_topology_disruption import paired_seed_bootstrap
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.ga import GAConfig,genetic_algorithm
from sensorplacement.bpso import BPSOConfig,binary_pso
from sensorplacement.minimax_risk import scenario_weights,score_vector
from sensorplacement.distributional_robustness import worst_case_l1
from sensorplacement.topology_disruption import path_digest

# Precommitted, no data-driven choice of radius or reference distribution.
REGIMES={'uniform_r0':('uniform',0.0),
         'uniform_r05':('uniform',0.5),
         'uniform_r10':('uniform',1.0),
         'uniform_r20':('uniform',2.0),
         'bridge_r10':('bridge_focus',1.0)}
METHODS=('GA_uniform_r0','GA_uniform_r05','GA_uniform_r10','GA_uniform_r20',
         'GA_bridge_r10','BPSO_uniform_r10','random_uniform_r10',
         'GA_nominal_costmatched','BPSO_nominal_costmatched')
HOLD=('minimum','uniform','route_focus','partition_focus')


def placement_scores(cases,sensors):
    return tuple(coverage(sc,sensors) for sc in cases)


def fitness_vector(vals,base_weights,regime):
    _,radius=REGIMES[regime]
    return worst_case_l1(vals,base_weights[REGIMES[regime][0]],radius)[0]


def train_oracle(cases,eligible,k,weights,*,limit):
    count=math.comb(len(eligible),k)
    if count>limit:raise ValueError(f'{count} exact placements exceed oracle limit {limit}')
    oracle={r:(None,-math.inf) for r in REGIMES}
    for sensors in itertools.combinations(eligible,k):
        vals=placement_scores(cases,sensors)
        for regime in REGIMES:
            objective=fitness_vector(vals,weights,regime)
            old,oldval=oracle[regime]
            if objective>oldval+1e-12 or (abs(objective-oldval)<=1e-12 and (old is None or sensors<old)):
                oracle[regime]=(sensors,objective)
    return oracle,count,count*len(cases)


def search(base,train,weighting,method,*,seed,budget,population):
    if method.endswith('_nominal_costmatched'):
        scorer=None;objective_calls=budget*len(train);raw_per_candidate=1
    else:
        regime=method.split('_',1)[1]
        def scorer(sensors):
            return fitness_vector(placement_scores(train,sensors),weighting,regime)
        objective_calls=budget;raw_per_candidate=len(train)
    if method.startswith('GA_'):
        x=genetic_algorithm(base,seed=seed,config=GAConfig(population_size=population,
               evaluation_budget=objective_calls),scorer=scorer).result
        result=x.sensors;spent=x.evaluations
    elif method.startswith('BPSO_'):
        x=binary_pso(base,seed=seed,config=BPSOConfig(swarm_size=population,
               evaluation_budget=objective_calls),scorer=scorer).result
        result=x.sensors;spent=x.evaluations
    elif method=='random_uniform_r10':
        rng=Random(seed);result=None;best=-math.inf
        for _ in range(objective_calls):
            s=tuple(sorted(rng.sample(base.eligible,base.sensor_budget)))
            metric=scorer(s)
            if metric>best+1e-12 or (abs(metric-best)<=1e-12 and (result is None or s<result)):
                best=metric;result=s
        spent=objective_calls
    else:raise ValueError(method)
    if spent!=objective_calls or len(result)!=base.sensor_budget:
        raise AssertionError('Invalid candidate count or infeasible selection')
    return tuple(result),spent,spent*raw_per_candidate


def execute(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--topologies',nargs='+',choices=list(SCENARIOS),default=list(SCENARIOS))
    p.add_argument('--runs',type=int,default=15)
    p.add_argument('--evaluations',type=int,default=100)
    p.add_argument('--population-size',type=int,default=20)
    p.add_argument('--paths-per-pair',type=int,default=12)
    p.add_argument('--seed-start',type=int,default=92400)
    p.add_argument('--event-seed',type=int,default=72200)
    p.add_argument('--oracle-limit',type=int,default=5000)
    p.add_argument('--bootstrap',type=int,default=1000)
    p.add_argument('--output-root',type=Path,default=ROOT/'results/E24_distributionally_robust')
    args=p.parse_args(argv)
    if args.runs<2 or args.evaluations<args.population_size or args.population_size<3 or args.paths_per_pair<1 or args.oracle_limit<1 or args.bootstrap<100:
        raise ValueError('Invalid experiment settings')
    if len(set(args.topologies))!=len(args.topologies) or not args.topologies:raise ValueError('Duplicate or missing topologies')
    out=args.output_root;out.mkdir(parents=True,exist_ok=True)
    runs=[];summary=[];refs=[];events=[];probabilities=[];comparisons=[];sources=[]
    for ti,name in enumerate(args.topologies):
        src=ROOT/'data/topologies'/f'{name}_derived.json'
        graph,_=load_topology(src);spec=SCENARIOS[name]
        base=build_scenario(graph,lookup_nodes(graph,spec['entries']),lookup_nodes(graph,spec['targets']),
                            spec['k'],args.paths_per_pair)
        train_group,hold_group=scenario_groups(graph,base,paths_per_pair=args.paths_per_pair,event_seed=args.event_seed+ti)
        train=tuple(e[2] for e in train_group);hold=tuple(e[2] for e in hold_group)
        weights={r:scenario_weights(train_group,r,split='train') for r in ('uniform','bridge_focus')}
        hold_weights={r:scenario_weights(hold_group,r,split='holdout') for r in ('uniform','route_focus','partition_focus')}
        reference,n,oracle_calls=train_oracle(train,base.eligible,base.sensor_budget,weights,limit=args.oracle_limit)
        for r,(s,value) in reference.items():
            refs.append({'topology':name,'regime':r,'exact_training_maximum':value,
                         'best_sensors':';'.join(s),'exact_placements':n,
                         'oracle_scenario_coverage_calls_once_per_placement':oracle_calls})
        for split,group in [('train',train_group),('holdout',hold_group)]:
            for eid,kind,sc in group:
                events.append({'topology':name,'split':split,'event_id':eid,'kind':kind,
                               'path_sha256':path_digest(sc),'path_count':len(sc.paths)})
        for regime,w in weights.items():
            for (eid,kind,_),prob in zip(train_group,w):
                probabilities.append({'topology':name,'regime':regime,'event_id':eid,'kind':kind,'assumed_probability':prob})
        sources.append({'topology':name,'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
                        'eligible':len(base.eligible),'sensors':base.sensor_budget,
                        'exact_placements':n,'train_scenarios':len(train),'holdout_scenarios':len(hold)})
        for seed in range(args.seed_start,args.seed_start+args.runs):
            for method in METHODS:
                selected,calls,raw=search(base,train,weights,method,seed=seed,budget=args.evaluations,population=args.population_size)
                vals=placement_scores(train,selected)
                if '_nominal_costmatched' not in method:
                    regime=method.split('_',1)[1]
                    training_obj=fitness_vector(vals,weights,regime)
                    if training_obj>reference[regime][1]+1e-9:raise AssertionError('Training oracle bound exceeded')
                else:training_obj=coverage(base,selected)
                hvals=placement_scores(hold,selected)
                row={'topology':name,'method':method,'seed':seed,'sensors':';'.join(selected),
                     'candidate_evaluations':calls,'optimization_scenario_calls':raw,
                     'nominal_coverage':coverage(base,selected),'training_objective':training_obj,
                     'holdout_minimum':min(hvals)}
                for regime,probs in hold_weights.items():
                    row['holdout_'+regime]=score_vector(hvals,probs).weighted
                runs.append(row)
        for method in METHODS:
            subset=[r for r in runs if r['topology']==name and r['method']==method]
            for metric in ('holdout_minimum','holdout_uniform','holdout_route_focus','holdout_partition_focus'):
                vals=[r[metric] for r in subset]
                summary.append({'topology':name,'method':method,'metric':metric,'runs':len(vals),
                                'mean':statistics.mean(vals),'std':statistics.stdev(vals),
                                'candidate_evaluations':subset[0]['candidate_evaluations'],
                                'optimization_scenario_calls':subset[0]['optimization_scenario_calls']})
        mapping={(r['method'],r['seed']):r for r in runs if r['topology']==name}
        pairs=[('GA_uniform_r10','GA_uniform_r0'),('GA_uniform_r10','GA_uniform_r20'),
               ('GA_uniform_r10','GA_nominal_costmatched'),('GA_uniform_r10','random_uniform_r10'),
               ('GA_uniform_r10','BPSO_uniform_r10'),('GA_bridge_r10','GA_uniform_r10')]
        for left,right in pairs:
            for metric in ('holdout_minimum','holdout_uniform','holdout_route_focus','holdout_partition_focus'):
                diffs=[mapping[left,seed][metric]-mapping[right,seed][metric]
                       for seed in range(args.seed_start,args.seed_start+args.runs)]
                mean,lo,hi=paired_seed_bootstrap(diffs,seed=args.seed_start+10000*ti+len(comparisons),reps=args.bootstrap)
                comparisons.append({'topology':name,'left':left,'right':right,'metric':metric,
                                    'mean_difference':mean,'bootstrap_low':lo,'bootstrap_high':hi,'runs':len(diffs)})
        print(f'{name:<12} exact placements={n}; uniform-radius-1 oracle={reference["uniform_r10"][1]:.4f}',flush=True)
    for fn,rows in [('runs.csv',runs),('summary.csv',summary),('training_oracle.csv',refs),
                    ('event_catalogue.csv',events),('assumed_probabilities.csv',probabilities),
                    ('paired_bootstrap.csv',comparisons)]:write_csv(out/fn,rows)
    figure,axes=plt.subplots(1,len(args.topologies),figsize=(5.2*len(args.topologies),4.5),sharey=True)
    axes=[axes] if len(args.topologies)==1 else list(axes)
    shown=('GA_uniform_r0','GA_uniform_r05','GA_uniform_r10','GA_uniform_r20','GA_bridge_r10','GA_nominal_costmatched')
    for axis,name in zip(axes,args.topologies):
        xs=range(len(shown))
        for offset,metric,color in [(-.19,'holdout_uniform','tab:blue'),(.19,'holdout_minimum','tab:orange')]:
            vals=[next(r['mean'] for r in summary if r['topology']==name and r['method']==method and r['metric']==metric)
                  for method in shown]
            axis.bar([x+offset for x in xs],vals,width=.38,label=metric.replace('holdout_',''),color=color)
        axis.set_title(name);axis.set_xticks(list(xs));axis.set_xticklabels([s.replace('GA_','').replace('_','\n') for s in shown],rotation=27,fontsize=7,ha='right')
        axis.set_ylim(0,1);axis.grid(alpha=.2,axis='y')
    axes[0].set_ylabel('Coverage of original simulated demand')
    axes[-1].legend(fontsize=8)
    figure.suptitle('E24: held-out distribution shift vs L1 robust radius (same scoring budget)')
    figure.tight_layout();figure.savefig(out/'distributional_sensitivity.png',dpi=150);plt.close(figure)
    manifest={'experiment':'E24 distributionally robust scenario-probability uncertainty',
              'topologies':sources,'runs_per_method_topology':args.runs,'methods':list(METHODS),
              'regimes':{key:{'centre':v[0],'radius':v[1]} for key,v in REGIMES.items()},
              'event_seed':args.event_seed,'seed_start':args.seed_start,'candidate_budget':args.evaluations,
              'population':args.population_size,'paths_per_pair':args.paths_per_pair,'bootstrap':args.bootstrap,
              'oracle_limit':args.oracle_limit,'optimization_scenario_calls':sum(r['optimization_scenario_calls'] for r in runs),
              'run_count':len(runs),'training_scenarios':6,'holdout_scenarios':8,
              'comparison_cost':'Each robust candidate evaluates 6 scenarios; nominal cost-matched evaluates 600 nominal candidates. Training exact references and holdout evaluation excluded from optimizer budgets.',
              'uncertainty_set':'L1 ball {p >= 0, sum(p)=1, ||p-p0||_1<=radius} over 6 PREDEFINED training scenarios; not an empirical confidence region',
              'holdout_use':'Evaluation only; no training or hyperparameter selection uses 8 holdout scenarios',
              'physical_network_measurements':False,
              'files_sha256':{fn:hashlib.sha256((out/fn).read_bytes()).hexdigest() for fn in
                ('runs.csv','summary.csv','training_oracle.csv','event_catalogue.csv','assumed_probabilities.csv','paired_bootstrap.csv','distributional_sensitivity.png')}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(f'E24 complete: {len(runs)} stochastic runs; {manifest["optimization_scenario_calls"]:,} optimisation scenario coverage calls',flush=True)
    return out

if __name__=='__main__':execute()
