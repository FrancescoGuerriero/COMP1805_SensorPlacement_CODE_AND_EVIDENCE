#!/usr/bin/env python3
"""E23: minimax vs assumed failure priors, with unseen disruption scenarios.

All event weights are *hypothetical* and condition on a predeclared scenario list.
A held-out three-link cascade has no same-class training event; flag that OOD
shift explicitly. Evaluation-budget comparison reports both candidate fitness
calls and underlying per-scenario coverage calculations.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,statistics,sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS
from run_e22_predeployment_risk import scenario_groups
from run_e20_topology_disruption import paired_seed_bootstrap
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.topology_disruption import path_digest
from sensorplacement.failure_priors import (Case,PROFILES,validate_cases,prior_weights,
    case_coverages,metric_from_values,objective,exact_optimum,random_optimum)
from sensorplacement.ga import GAConfig,genetic_algorithm
from sensorplacement.bpso import BPSOConfig,binary_pso

METHODS=(
    'GA_uniform','BPSO_uniform','random_uniform',
    'GA_partition_heavy','BPSO_partition_heavy',
    'GA_route_heavy','BPSO_route_heavy',
    'GA_minimax','BPSO_minimax','random_minimax',
    'GA_hybrid','BPSO_hybrid',
    'GA_nominal','BPSO_nominal',
    'GA_nominal_costmatched','BPSO_nominal_costmatched',
)

def write_csv(path,rows):
    if not rows:raise ValueError(f'No records: {path}')
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

def category(event_id):
    if event_id=='nominal':return 'nominal'
    if event_id.startswith('e20_high_usage'):return 'high_usage'
    if event_id.startswith('e20_uniform'):return 'uniform_link'
    if event_id.startswith('e20_route_shift'):return 'route'
    if event_id.startswith('e21_bridge'):return 'bridge'
    if event_id.startswith('e21_double'):return 'double'
    if event_id.startswith('e21_triple'):return 'triple'
    raise ValueError(f'Unknown event family: {event_id}')

def balanced_split(graph,base,*,paths_per_pair,event_seed):
    """Reassign E22's 14 original events; each known failure family has a holdout.

    Train: nominal + 2 high-usage + 2 random-link + 1 route shift +
    1 bridge + 1 two-link cut (8). Test: third high-usage, third random-link,
    second route shift, second bridge, second two-link cut, triple cascade (6).
    Triple cascade is deliberately out-of-training-family.
    """
    original_train,original_test=scenario_groups(graph,base,paths_per_pair=paths_per_pair,event_seed=event_seed)
    byid={name:Case(name,category(name),sc) for name,_,sc in original_train+original_test}
    tr=('nominal','e20_high_usage_01','e20_high_usage_02',
        'e20_uniform_01','e20_uniform_02','e20_route_shift_01',
        'e21_bridge_01','e21_double_01')
    te=('e20_high_usage_03','e20_uniform_03','e20_route_shift_03',
        'e21_bridge_02','e21_double_02','e21_triple_01')
    if set(tr+te)!=set(byid):raise AssertionError('Unexpected E20/E21 event identifiers')
    train,test=tuple(byid[n] for n in tr),tuple(byid[n] for n in te)
    validate_cases(train);validate_cases(test)
    return train,test

def objective_for_method(method):
    if method.endswith('_nominal') or method.endswith('_nominal_costmatched'):
        return 'nominal','uniform'
    if method.endswith('_minimax'):return 'minimax','uniform'
    if method.endswith('_hybrid'):return 'hybrid','uniform'
    if method.endswith('_partition_heavy'):return 'expected','partition_heavy'
    if method.endswith('_route_heavy'):return 'expected','route_heavy'
    if method.endswith('_uniform'):return 'expected','uniform'
    raise ValueError(method)

def choose(base,train,method,seed,budget,population):
    kind,profile=objective_for_method(method)
    candidate_budget=budget*len(train) if method.endswith('_costmatched') else budget
    score=(None if kind=='nominal' else lambda chosen:objective(train,chosen,kind,profile))
    if method.startswith('GA_'):
        result=genetic_algorithm(base,seed=seed,config=GAConfig(population_size=population,
            evaluation_budget=candidate_budget),scorer=score).result
        selected,fitness_calls,fitness_score=result.sensors,result.evaluations,result.weighted_coverage
    elif method.startswith('BPSO_'):
        result=binary_pso(base,seed=seed,config=BPSOConfig(swarm_size=population,
            evaluation_budget=candidate_budget),scorer=score).result
        selected,fitness_calls,fitness_score=result.sensors,result.evaluations,result.weighted_coverage
    elif method.startswith('random_'):
        selected,fitness_score,fitness_calls=random_optimum(train,kind,profile,seed=seed,evaluations=candidate_budget)
    else:raise ValueError(method)
    if fitness_calls!=candidate_budget or len(selected)!=base.sensor_budget:
        raise AssertionError('Invalid candidate budget or placement')
    check=(coverage(base,selected) if kind=='nominal' else objective(train,selected,kind,profile))
    if abs(fitness_score-check)>1e-10:raise AssertionError('Reported fitness disagrees with independent evaluation')
    return selected,fitness_calls,fitness_score,(1 if kind=='nominal' else len(train))

def execute(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--topologies',nargs='+',choices=list(SCENARIOS),default=list(SCENARIOS))
    ap.add_argument('--runs',type=int,default=15)
    ap.add_argument('--evaluations',type=int,default=100)
    ap.add_argument('--population-size',type=int,default=20)
    ap.add_argument('--paths-per-pair',type=int,default=12)
    ap.add_argument('--seed-start',type=int,default=92300)
    ap.add_argument('--event-seed',type=int,default=72200)
    ap.add_argument('--bootstrap',type=int,default=1000)
    ap.add_argument('--oracle-limit',type=int,default=5000)
    ap.add_argument('--output-root',type=Path,default=ROOT/'results/E23_failure_priors')
    a=ap.parse_args(argv)
    if a.runs<2 or a.evaluations<a.population_size or a.population_size<3 or a.paths_per_pair<1 or a.bootstrap<100:
        raise ValueError('Invalid experiment budgets/parameters')
    if len(set(a.topologies))!=len(a.topologies) or a.oracle_limit<1:raise ValueError('Invalid topology/oracle selection')
    out=a.output_root;out.mkdir(parents=True,exist_ok=True)
    events=[];runs=[];summ=[];oracles=[];pairs=[];sources=[];profile_rows=[]
    for topo_index,name in enumerate(a.topologies):
        path=ROOT/'data/topologies'/f'{name}_derived.json'
        graph,_=load_topology(path);spec=SCENARIOS[name]
        base=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                            lookup_nodes(graph,spec['targets']),spec['k'],a.paths_per_pair)
        train,test=balanced_split(graph,base,paths_per_pair=a.paths_per_pair,event_seed=a.event_seed+topo_index)
        sources.append({'topology':name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                        'eligible':len(base.eligible),'sensor_budget':base.sensor_budget})
        for split,items in [('train',train),('holdout',test)]:
            for profile in PROFILES:
                weights=prior_weights(items,profile)
                for case,w in zip(items,weights):
                    profile_rows.append({'topology':name,'split':split,'profile':profile,'event_id':case.event_id,
                        'assumed_conditional_weight':w})
            for case in items:
                events.append({'topology':name,'split':split,'event_id':case.event_id,'category':case.category,
                               'scenario_sha256':path_digest(case.scenario), 'path_count':len(case.scenario.paths)})
        for kind,profile in [('expected','uniform'),('expected','partition_heavy'),
                             ('expected','route_heavy'),('minimax','uniform'),('hybrid','uniform')]:
            tr_sol,tr_best,checked=exact_optimum(train,kind,profile,max_combinations=a.oracle_limit)
            te_sol,te_best,_=exact_optimum(test,kind,profile,max_combinations=a.oracle_limit)
            oracles.append({'topology':name,'objective':kind,'profile':profile,
                'train_exact_score':tr_best,'train_exact_sensors':';'.join(tr_sol),
                'holdout_oracle_RETROSPECTIVE':te_best,'holdout_oracle_sensors_RETROSPECTIVE':';'.join(te_sol),
                'combination_count':checked})
        for seed in range(a.seed_start,a.seed_start+a.runs):
            for method in METHODS:
                selected,calls,reported,factor=choose(base,train,method,seed,a.evaluations,a.population_size)
                tr_values=case_coverages(train,selected);te_values=case_coverages(test,selected)
                tw_uniform=prior_weights(train,'uniform');hw_uniform=prior_weights(test,'uniform')
                row={'topology':name,'method':method,'seed':seed,'selected_sensors':';'.join(selected),
                     'candidate_fitness_calls':calls,'optimisation_scenario_calls':calls*factor,
                     'reported_training_fitness':reported,'nominal_coverage':coverage(base,selected),
                     'train_uniform':metric_from_values(tr_values,tw_uniform,'expected'),
                     'train_minimax':min(tr_values),
                     'holdout_uniform':metric_from_values(te_values,hw_uniform,'expected'),
                     'holdout_partition_heavy':metric_from_values(te_values,prior_weights(test,'partition_heavy'),'expected'),
                     'holdout_route_heavy':metric_from_values(te_values,prior_weights(test,'route_heavy'),'expected'),
                     'holdout_minimax':min(te_values),
                     'holdout_hybrid':metric_from_values(te_values,hw_uniform,'hybrid'),
                     'holdout_cascade':te_values[-1]}
                # Reference scores are objective values from TRAIN ONLY.
                kind,profile=objective_for_method(method)
                if kind!='nominal':
                    expected=objective(train,selected,kind,profile)
                    if abs(expected-reported)>1e-9:raise AssertionError('Training leakage/score mismatch')
                runs.append(row)
        local=[r for r in runs if r['topology']==name]
        for method in METHODS:
            vals=[r for r in local if r['method']==method]
            summary={'topology':name,'method':method,'runs':len(vals),
                     'candidate_calls_per_run':vals[0]['candidate_fitness_calls'],
                     'scenario_calls_per_run':vals[0]['optimisation_scenario_calls']}
            for metric in ('holdout_uniform','holdout_partition_heavy','holdout_route_heavy',
                           'holdout_minimax','holdout_hybrid','holdout_cascade','train_minimax','nominal_coverage'):
                summary['mean_'+metric]=statistics.mean(v[metric] for v in vals)
                summary['sd_'+metric]=statistics.stdev(v[metric] for v in vals)
            summ.append(summary)
        by={(r['method'],r['seed']):r for r in local}
        compare=[('GA_minimax','GA_uniform','holdout_minimax'),
                 ('BPSO_minimax','BPSO_uniform','holdout_minimax'),
                 ('GA_minimax','random_minimax','holdout_minimax'),
                 ('GA_partition_heavy','GA_uniform','holdout_partition_heavy'),
                 ('GA_route_heavy','GA_uniform','holdout_route_heavy'),
                 ('GA_uniform','random_uniform','holdout_uniform'),
                 ('GA_uniform','BPSO_uniform','holdout_uniform'),
                 ('GA_minimax','GA_nominal_costmatched','holdout_minimax'),
                 ('GA_uniform','GA_nominal_costmatched','holdout_uniform')]
        for j,(left,right,metric) in enumerate(compare):
            diffs=[by[(left,seed)][metric]-by[(right,seed)][metric] for seed in range(a.seed_start,a.seed_start+a.runs)]
            avg,lo,hi=paired_seed_bootstrap(diffs,seed=a.seed_start+topo_index*500+j,reps=a.bootstrap)
            pairs.append({'topology':name,'left':left,'right':right,'holdout_metric':metric,
                          'mean_difference':avg,'bootstrap_95_low':lo,'bootstrap_95_high':hi,
                          'seeds':a.runs})
        print(name,'| GA minimax',f'{next(x for x in summ if x["topology"]==name and x["method"]=="GA_minimax")["mean_holdout_minimax"]:.3f}',
              '| GA uniform',f'{next(x for x in summ if x["topology"]==name and x["method"]=="GA_uniform")["mean_holdout_minimax"]:.3f}')
    write_csv(out/'event_catalogue.csv',events);write_csv(out/'assumed_prior_weights.csv',profile_rows)
    write_csv(out/'runs.csv',runs);write_csv(out/'summary.csv',summ)
    write_csv(out/'exact_references.csv',oracles);write_csv(out/'paired_bootstrap.csv',pairs)
    # Visualization reports scored holdout metrics, not model-selection training scores.
    fig,axes=plt.subplots(1,len(a.topologies),figsize=(4.8*len(a.topologies),5),squeeze=False,sharey=True)
    selection=('GA_uniform','GA_partition_heavy','GA_route_heavy','GA_minimax','GA_hybrid','GA_nominal_costmatched')
    labels=['Uniform','Partition prior','Route prior','Minimax','Hybrid','Nominal cost-match']
    for ax,name in zip(axes[0],a.topologies):
        rows={r['method']:r for r in summ if r['topology']==name}
        vals=[[rows[m]['mean_'+c] for m in selection] for c in ('holdout_uniform','holdout_partition_heavy','holdout_route_heavy','holdout_minimax')]
        for col,series in zip(('Equal weight','Partition-heavy','Route-heavy','Worst event'),vals):
            ax.plot(range(len(selection)),series,marker='o',label=col)
        ax.set_xticks(range(len(selection)));ax.set_xticklabels(labels,rotation=40,ha='right',fontsize=8)
        ax.set_title(name);ax.grid(alpha=.2);ax.set_ylim(0,1)
    axes[0][0].set_ylabel('Held-out simulated weighted coverage')
    axes[0][-1].legend(fontsize=7,loc='lower left')
    fig.suptitle('E23: sensitivity to hypothetical failure-event priors (not observed rates)',fontsize=11)
    fig.tight_layout();fig.savefig(out/'prior_sensitivity.png',dpi=150);plt.close(fig)
    manifest={'experiment':'E23 minimax and hypothetical failure-prior sensitivity',
         'topologies':sources,'methods':list(METHODS),'runs_per_method_topology':a.runs,
         'evaluations':a.evaluations,'population_size':a.population_size,
         'paths_per_pair':a.paths_per_pair,'seed_start':a.seed_start,'event_seed':a.event_seed,
         'bootstrap_reps':a.bootstrap,'training_scenarios':8,'holdout_scenarios':6,
         'event_split':'Train nominal, high01/02, uniform01/02, route01, bridge01, double01; holdout high03, uniform03, route03, bridge02, double02, triple01',
         'out_of_family_holdout':'triple cascade not represented in training',
         'hypothetical_profiles':{'uniform':'all weights 1','partition_heavy':'bridge/double/triple weights 5','route_heavy':'route shifts weight 5'},
         'no_empirical_failure_probability_claim':True,
         'weight_normalization':'separately within train and within holdout; conditional on listed events',
         'risk_objective':'expected weighted coverage, minimax, or 0.65*uniform mean+0.35*min',
         'costmatched_nominal_fitness_evaluations':a.evaluations*8,
         'raw_scenario_coverage_calls_total':sum(r['optimisation_scenario_calls'] for r in runs),
         'candidate_fitness_calls_total':sum(r['candidate_fitness_calls'] for r in runs),
         'stochastic_runs':len(runs),'exact_oracle_search':'train oracle for training objective, holdout oracle is retrospective diagnostic only',
         'physical_network_measurements':False,'source_data':'Historical Internet Topology Zoo connectivity; simulated security routing, outages, weights'}
    filenames=('event_catalogue.csv','assumed_prior_weights.csv','runs.csv','summary.csv',
               'exact_references.csv','paired_bootstrap.csv','prior_sensitivity.png')
    manifest['output_sha256']={f:hashlib.sha256((out/f).read_bytes()).hexdigest() for f in filenames}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print('E23 complete:',len(runs),'stochastic runs,',f'{manifest["raw_scenario_coverage_calls_total"]:,}',
          'per-scenario optimisation coverage calculations.')
    print('Outputs:',out)
    return out

if __name__=='__main__':execute()
