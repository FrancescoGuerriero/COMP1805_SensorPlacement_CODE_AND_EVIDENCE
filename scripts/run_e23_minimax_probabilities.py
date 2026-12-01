#!/usr/bin/env python3
"""E23: maximin versus hypothetical-probability placement under held-out disruptions.

Training uses only E22's six declared training scenarios. Eight held-out events
are scored post-selection, never used by an optimiser. Scenario frequencies are
ASSUMPTIONS, not observed event probabilities. Each risk scorer uses six raw
coverage computations per candidate; nominal cost-matched uses 6x candidates.
"""
from __future__ import annotations
import argparse,csv,hashlib,itertools,json,math,statistics,sys
from pathlib import Path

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
from sensorplacement.minimax_risk import scenario_weights,evaluate,score_vector
from sensorplacement.topology_disruption import path_digest
from random import Random

TRAIN_REGIMES=('uniform','nominal_focus','bridge_focus','high_usage_focus')
HOLD_REGIMES=('uniform','route_focus','partition_focus')
METHODS=('GA_minimax','BPSO_minimax','random_minimax',
         'GA_weighted_uniform','BPSO_weighted_uniform',
         'GA_weighted_bridge_focus','GA_weighted_high_usage_focus',
         'GA_nominal_costmatched')


def selection(base, train, weights, method, *,seed, budget,population):
    if method=='GA_nominal_costmatched':
        scorer=None;candidate_budget=budget*len(train);per_candidate=1
    elif method.endswith('_minimax'):
        scorer=lambda sensors:evaluate(train,sensors,weights).minimum
        candidate_budget=budget;per_candidate=len(train)
    else:
        scorer=lambda sensors:evaluate(train,sensors,weights).weighted
        candidate_budget=budget;per_candidate=len(train)
    if method.startswith('GA_'):
        result=genetic_algorithm(base,seed=seed,config=GAConfig(
            population_size=population,evaluation_budget=candidate_budget),scorer=scorer).result
        sensors=result.sensors;count=result.evaluations
    elif method.startswith('BPSO_'):
        result=binary_pso(base,seed=seed,config=BPSOConfig(
            swarm_size=population,evaluation_budget=candidate_budget),scorer=scorer).result
        sensors=result.sensors;count=result.evaluations
    elif method=='random_minimax':
        rng=Random(seed);winner=None;best=-math.inf
        for _ in range(candidate_budget):
            current=tuple(sorted(rng.sample(base.eligible,base.sensor_budget)))
            value=scorer(current)
            if value>best+1e-12 or (abs(value-best)<=1e-12 and (winner is None or current<winner)):
                best=value;winner=current
        sensors=winner;count=candidate_budget
    else:raise ValueError(method)
    if count!=candidate_budget or len(sensors)!=base.sensor_budget:
        raise AssertionError('Candidate budget or sensor constraint mismatch')
    return tuple(sensors),count,count*per_candidate


def oracle(cases,train_weights,hold_weights,*,limit):
    """Exact maximin and weighted training references; holdout only descriptive.

    Enumerates all placements once, evaluating their scenario vectors once.
    Never use retrospective held-out scores to select the training placement.
    """
    k=cases[0].sensor_budget;n=math.comb(len(cases[0].eligible),k)
    if n>limit:raise ValueError(f'Exact oracle requires {n} placements > limit={limit}')
    output={key:(None,-math.inf,None) for key in ('maximin',)+tuple(f'weighted_{r}' for r in TRAIN_REGIMES)}
    for selection in itertools.combinations(cases[0].eligible,k):
        vals=tuple(coverage(c,selection) for c in cases)
        for objective in output:
            value=min(vals) if objective=='maximin' else score_vector(vals,train_weights[objective.removeprefix('weighted_')]).weighted
            old,oldval,oldvals=output[objective]
            if value>oldval+1e-12 or (abs(value-oldval)<=1e-12 and (old is None or selection<old)):
                output[objective]=(selection,value,vals)
    return output,n


def execute(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--topologies',nargs='+',choices=list(SCENARIOS),default=list(SCENARIOS))
    p.add_argument('--runs',type=int,default=15)
    p.add_argument('--evaluations',type=int,default=100)
    p.add_argument('--population-size',type=int,default=20)
    p.add_argument('--paths-per-pair',type=int,default=12)
    p.add_argument('--seed-start',type=int,default=92300)
    p.add_argument('--event-seed',type=int,default=72200)
    p.add_argument('--oracle-limit',type=int,default=5000)
    p.add_argument('--bootstrap',type=int,default=1000)
    p.add_argument('--output-root',type=Path,default=ROOT/'results/E23_minimax_probability')
    a=p.parse_args(argv)
    if a.runs<2 or a.evaluations<a.population_size or a.population_size<3 or a.bootstrap<100 or a.paths_per_pair<1 or a.oracle_limit<1:
        raise ValueError('Invalid experiment parameters')
    if not a.topologies or len(set(a.topologies))!=len(a.topologies):raise ValueError('Repeated or absent topologies')
    out=a.output_root;out.mkdir(parents=True,exist_ok=True)
    runs=[];summaries=[];checks=[];events=[];references=[];pairs=[];probs=[];sources=[]
    for idx,name in enumerate(a.topologies):
        source=ROOT/'data/topologies'/f'{name}_derived.json'
        graph,_=load_topology(source);spec=SCENARIOS[name]
        base=build_scenario(graph,lookup_nodes(graph,spec['entries']),lookup_nodes(graph,spec['targets']),spec['k'],a.paths_per_pair)
        train_group,hold_group=scenario_groups(graph,base,paths_per_pair=a.paths_per_pair,event_seed=a.event_seed+idx)
        train=tuple(x[2] for x in train_group);hold=tuple(x[2] for x in hold_group)
        wp={reg:scenario_weights(train_group,reg,split='train') for reg in TRAIN_REGIMES}
        hp={reg:scenario_weights(hold_group,reg,split='holdout') for reg in HOLD_REGIMES}
        exact,n=oracle(train,wp,hp,limit=a.oracle_limit)
        for r,(opt_sensors,value,vec) in exact.items():
            references.append({'topology':name,'objective':r,'exact_training_best':value,
                               'best_sensors':';'.join(opt_sensors),'exact_placements':n,
                               'train_scenario_calls_once_per_placement':n*len(train)})
        for split,group,weighting in [('train',train_group,wp),('holdout',hold_group,hp)]:
            for regime,weights in weighting.items():
                for (eid,kind,sc),w in zip(group,weights):
                    probs.append({'topology':name,'split':split,'regime':regime,'event_id':eid,
                                  'kind':kind,'assumed_probability':w})
            for eid,kind,sc in group:
                events.append({'topology':name,'split':split,'event_id':eid,'kind':kind,
                               'path_sha256':path_digest(sc),'paths':len(sc.paths)})
        sources.append({'topology':name,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                        'eligible':len(base.eligible),'sensors':base.sensor_budget,'exact_cases':n})
        for seed in range(a.seed_start,a.seed_start+a.runs):
            for method in METHODS:
                if method.endswith('_minimax') or method=='GA_nominal_costmatched':weighting=wp['uniform']
                else:
                    key=method.split('_weighted_',1)[1];weighting=wp[key]
                selected,nfit,raw=selection(base,train,weighting,method,seed=seed,budget=a.evaluations,population=a.population_size)
                tr=evaluate(train,selected,wp['uniform']);ho=evaluate(hold,selected,hp['uniform'])
                obj='maximin' if method.endswith('_minimax') else (
                    'weighted_'+method.split('_weighted_',1)[1] if '_weighted_' in method else None)
                if obj is not None:
                    target=tr.minimum if obj=='maximin' else evaluate(train,selected,wp[obj.removeprefix('weighted_')]).weighted
                    if target>exact[obj][1]+1e-9:raise AssertionError('Training score exceeds exact maximum')
                row={'topology':name,'method':method,'seed':seed,'sensors':';'.join(selected),
                     'candidate_evaluations':nfit,'scenario_coverage_calls':raw,
                     'nominal_coverage':coverage(base,selected),'train_minimum':tr.minimum,
                     'train_uniform_mean':tr.weighted,'holdout_minimum':ho.minimum,
                     'holdout_uniform':ho.weighted}
                for h in HOLD_REGIMES:
                    row[f'holdout_{h}']=evaluate(hold,selected,hp[h]).weighted
                runs.append(row)
        for method in METHODS:
            group=[r for r in runs if r['topology']==name and r['method']==method]
            for score in ('holdout_minimum',)+tuple(f'holdout_{h}' for h in HOLD_REGIMES):
                vals=[float(r[score]) for r in group]
                summaries.append({'topology':name,'method':method,'metric':score,'runs':len(vals),
                                  'mean':statistics.mean(vals),'sd':statistics.stdev(vals),
                                  'candidate_evaluations':group[0]['candidate_evaluations'],
                                  'scenario_coverage_calls':group[0]['scenario_coverage_calls']})
        by={(r['method'],r['seed']):r for r in runs if r['topology']==name}
        for left,right in [('GA_minimax','GA_weighted_uniform'),('GA_minimax','GA_nominal_costmatched'),
                           ('GA_weighted_bridge_focus','GA_weighted_uniform'),
                           ('GA_weighted_high_usage_focus','GA_weighted_uniform'),
                           ('GA_minimax','random_minimax'),('BPSO_minimax','random_minimax')]:
            for metric in ('holdout_minimum','holdout_uniform','holdout_route_focus','holdout_partition_focus'):
                diffs=[float(by[(left,seed)][metric])-float(by[(right,seed)][metric])
                       for seed in range(a.seed_start,a.seed_start+a.runs)]
                avg,lo,hi=paired_seed_bootstrap(diffs,seed=a.seed_start+idx*1000+len(pairs),reps=a.bootstrap)
                pairs.append({'topology':name,'left':left,'right':right,'metric':metric,
                              'mean_difference':avg,'bootstrap_low':lo,'bootstrap_high':hi,'runs':a.runs})
        print(f'{name:<12} exact placements={n}; training minimax optimum={exact["maximin"][1]:.4f}')
    write_csv(out/'runs.csv',runs);write_csv(out/'summary.csv',summaries)
    write_csv(out/'assumed_probabilities.csv',probs);write_csv(out/'event_catalogue.csv',events)
    write_csv(out/'exact_training_references.csv',references);write_csv(out/'paired_bootstrap.csv',pairs)
    # Show objective effects on heldout, not model training scores.
    fig,axs=plt.subplots(1,len(a.topologies),figsize=(5*len(a.topologies),4.8),sharey=True)
    axs=[axs] if len(a.topologies)==1 else list(axs)
    for ax,name in zip(axs,a.topologies):
        labels=('GA_minimax','GA_weighted_uniform','GA_weighted_bridge_focus',
                'GA_weighted_high_usage_focus','GA_nominal_costmatched')
        cats=('holdout_minimum','holdout_uniform','holdout_route_focus','holdout_partition_focus')
        xs=range(len(labels));width=.2
        for j,c in enumerate(cats):
            vals=[next(row['mean'] for row in summaries if row['topology']==name and row['method']==m and row['metric']==c)
                  for m in labels]
            ax.bar([x+(j-1.5)*width for x in xs],vals,width,label=c.removeprefix('holdout_'))
        ax.set_xticks(list(xs));ax.set_xticklabels([m.replace('GA_','').replace('_','\n') for m in labels],rotation=30,ha='right',fontsize=7)
        ax.set_title(name);ax.grid(axis='y',alpha=.2);ax.set_ylim(0,1)
        if ax==axs[0]:ax.set_ylabel('Coverage of original simulated demand')
    axs[-1].legend(fontsize=7,loc='upper left')
    fig.suptitle('E23 sensitivity: held-out performance under hypothetical event distributions')
    fig.tight_layout();fig.savefig(out/'probability_sensitivity.png',dpi=150);plt.close(fig)
    manifest={'experiment':'E23 minimax and hypothetical failure probability sensitivity',
              'methods':list(METHODS),'runs_per_method_topology':a.runs,'candidate_budget':a.evaluations,
              'population':a.population_size,'seed_start':a.seed_start,'event_seed':a.event_seed,
              'paths_per_pair':a.paths_per_pair,'bootstrap':a.bootstrap,'oracle_limit':a.oracle_limit,
              'training_event_split':'Reuse E22 (nominal,3 high-use link outages,2 bridges)',
              'heldout_event_split':'Reuse E22 (3 uniform cuts,2 route shifts,2 dual cuts,1 cascade)',
              'event_probabilities':'hypothetical; no observed frequencies; predeclared event category multipliers',
              'cost_note':'Risk candidates cost six scenario coverage calls; nominal baseline uses 6x objective candidates. Exact training references are offline, not counted in heuristic budget.',
              'physical_network_measurements':False,'topologies':sources,'run_count':len(runs),
              'raw_optimization_scenario_calls':sum(r['scenario_coverage_calls'] for r in runs),
              'oracle_training_scenario_calls':sum(ref['train_scenario_calls_once_per_placement'] for ref in references if ref['objective']=='maximin'),
              'files_sha256':{k:hashlib.sha256((out/k).read_bytes()).hexdigest() for k in
                              ('runs.csv','summary.csv','assumed_probabilities.csv','event_catalogue.csv',
                               'exact_training_references.csv','paired_bootstrap.csv','probability_sensitivity.png')}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(f'E23 complete: {len(runs)} stochastic runs, {manifest["raw_optimization_scenario_calls"]:,} raw scenario coverage evaluations')
    print('Results:',out)
    return out

if __name__=='__main__':execute()
