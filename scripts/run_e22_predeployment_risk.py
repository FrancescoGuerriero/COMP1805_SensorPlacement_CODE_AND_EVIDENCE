#!/usr/bin/env python3
"""E22: pre-disruption risk-aware GA/BPSO on train events; test on held-out events.

Historical graphs ONLY; security endpoints, path weights and outage selection are
simulated. Uniform scenario weights are design choices, not failure probabilities.
Reported fitness calls are NOT equal-computation across single- and multi-case
objectives; include an approximately cost-matched nominal control.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,statistics,sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS
from run_e20_topology_disruption import paired_seed_bootstrap
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.topology_disruption import build_disruptions,path_digest
from sensorplacement.partition_failures import make_events
from sensorplacement.ga import GAConfig,genetic_algorithm
from sensorplacement.bpso import BPSOConfig,binary_pso
from sensorplacement.risk_placement import risk_metrics,exact_risk_optimum,greedy_risk,random_risk
from sensorplacement.baselines import greedy_placement,exhaustive_optimum


def write_csv(path,rows):
    if not rows:raise ValueError(f'No rows: {path}')
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def scenario_groups(graph,baseline,*,paths_per_pair,event_seed):
    """Predeclared train/held-out split (both from known simulated rules).

    Train: nominal + E20 3 high-usage outages + E21 2 bridge cuts.
    Test: E20 3 uniform outages + 2 route shifts + E21 two dual cuts +
    one 3-link cascade. No test route scores enter selection objective.
    """
    e20=build_disruptions(graph,baseline,max_paths_per_pair=paths_per_pair,
                          high_usage_links=3,uniform_links=3,
                          random_seed=event_seed,route_skips=(1,3))
    e21=make_events(graph,baseline,paths_per_pair=paths_per_pair,
                    bridge_count=2,cascade_pairs=2,triple_count=1)
    train=[('nominal','nominal',baseline)];holdout=[]
    for event in e20:
        label=('e20_'+event.event_id,event.event_type,event.scenario)
        (train if event.event_id.startswith('high_usage_') else holdout).append(label)
    for event in e21:
        label=('e21_'+event.event_id,event.kind,event.scenario)
        (train if event.kind=='single_bridge' else holdout).append(label)
    if len(train)!=6 or len(holdout)!=8:raise AssertionError('Expected 6 training and 8 held-out scenarios')
    if len({x[0] for x in train+holdout})!=14:raise AssertionError('Repeated scenario ID')
    return tuple(train),tuple(holdout)


def select(base,train,method,seed,evaluations,population):
    risk=method.endswith('_risk')
    score_fn=(lambda sensors:risk_metrics(train,sensors).objective) if risk else None
    spent=evaluations*len(train) if method.endswith('_costmatched') else evaluations
    if method.startswith('GA_'):
        x=genetic_algorithm(base,seed=seed,config=GAConfig(population_size=population,
                              evaluation_budget=spent),scorer=score_fn).result
    elif method.startswith('BPSO_'):
        x=binary_pso(base,seed=seed,config=BPSOConfig(swarm_size=population,
                        evaluation_budget=spent),scorer=score_fn).result
    elif method=='random_risk':
        sensors,m,n=random_risk(train,seed=seed,evaluations=spent)
        return sensors,n,m.objective, len(train)
    else:raise ValueError(method)
    if x.evaluations!=spent or len(x.sensors)!=base.sensor_budget:
        raise AssertionError('Search budget or feasibility violation')
    return x.sensors,x.evaluations,x.weighted_coverage,len(train) if risk else 1


def execute(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--topologies',nargs='+',choices=list(SCENARIOS),default=list(SCENARIOS))
    p.add_argument('--runs',type=int,default=20)
    p.add_argument('--evaluations',type=int,default=100)
    p.add_argument('--population-size',type=int,default=20)
    p.add_argument('--paths-per-pair',type=int,default=12)
    p.add_argument('--seed-start',type=int,default=92200)
    p.add_argument('--event-seed',type=int,default=72200)
    p.add_argument('--oracle-limit',type=int,default=5000)
    p.add_argument('--bootstrap',type=int,default=1000)
    p.add_argument('--output-root',type=Path,default=ROOT/'results/E22_predeployment_risk')
    a=p.parse_args(argv)
    if a.runs<2 or a.evaluations<a.population_size or a.population_size<3 or a.bootstrap<100:
        raise ValueError('Invalid runs, candidate budget, population or bootstrap repetitions')
    if a.paths_per_pair<1 or a.oracle_limit<1 or len(set(a.topologies))!=len(a.topologies):
        raise ValueError('Invalid scenario settings')
    out=a.output_root;out.mkdir(parents=True,exist_ok=True)
    methods=['GA_risk','BPSO_risk','random_risk','GA_nominal','BPSO_nominal',
             'GA_nominal_costmatched','BPSO_nominal_costmatched']
    records=[];refs=[];event_rows=[];sums=[];deltas=[];topologies=[]
    for topo_idx,name in enumerate(a.topologies):
        source=ROOT/'data/topologies'/f'{name}_derived.json'
        graph,_=load_topology(source); spec=SCENARIOS[name]
        base=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                            lookup_nodes(graph,spec['targets']),spec['k'],a.paths_per_pair)
        train_group,test_group=scenario_groups(graph,base,paths_per_pair=a.paths_per_pair,
                                               event_seed=a.event_seed+topo_idx)
        train=tuple(e[2] for e in train_group);test=tuple(e[2] for e in test_group)
        cases=math.comb(len(base.eligible),base.sensor_budget)
        if cases>a.oracle_limit:raise ValueError(f'{name}: exact oracle needs {cases} combinations')
        oracle_train,m_train,checks=exact_risk_optimum(train,max_combinations=a.oracle_limit)
        oracle_test,m_test,_=exact_risk_optimum(test,max_combinations=a.oracle_limit)
        g_risk,m_greedy,greedy_evals=greedy_risk(train)
        g_nom,_=greedy_placement(base)
        nom_exact=exhaustive_optimum(base,max_combinations=a.oracle_limit)
        for label,group in [(e,'train') for e in train_group]+[(e,'holdout') for e in test_group]:
            eid,etype,scenario=label
            event_rows.append({'topology':name,'split':group,'event_id':eid,'event_type':etype,
                               'path_sha256':path_digest(scenario), 'paths':len(scenario.paths),
                               'reachable_weight':round(sum(p.weight for p in scenario.paths),12)})
        refs.append({'topology':name,'placements_exhaustively_checked':checks,
                     'eligible_locations':len(base.eligible),'sensors':base.sensor_budget,
                     'train_risk_oracle':m_train.objective,'holdout_risk_oracle_RETROSPECTIVE':m_test.objective,
                     'train_oracle_sensors':';'.join(oracle_train),
                     'holdout_oracle_sensors_RETROSPECTIVE':';'.join(oracle_test),
                     'nominal_oracle_coverage':nom_exact.weighted_coverage,
                     'greedy_risk_score':m_greedy.objective,'greedy_risk_candidate_evals':greedy_evals,
                     'greedy_risk_raw_scenario_evals':greedy_evals*len(train),
                     'greedy_nominal_coverage':g_nom.weighted_coverage,
                     'greedy_nominal_evals':g_nom.evaluations})
        topologies.append({'topology':name,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                           'train_scenarios':len(train),'holdout_scenarios':len(test)})
        for seed in range(a.seed_start,a.seed_start+a.runs):
            for method in methods:
                sensors,nfitness,objective,raw_factor=select(base,train,method,seed,a.evaluations,a.population_size)
                mtrain=risk_metrics(train,sensors);mhold=risk_metrics(test,sensors)
                if mtrain.objective>m_train.objective+1e-9 or mhold.objective>m_test.objective+1e-9:
                    raise AssertionError('Exact Pareto bound violated')
                if method.endswith('_risk') and abs(objective-mtrain.objective)>1e-9:
                    raise AssertionError('Wrong risk objective in optimiser')
                if not method.endswith('_risk') and abs(objective-coverage(base,sensors))>1e-9:
                    raise AssertionError('Wrong nominal objective in optimiser')
                records.append({'topology':name,'method':method,'seed':seed,'sensors':';'.join(sensors),
                                'objective_candidate_evaluations':nfitness,
                                'optimisation_scenario_coverage_calls':nfitness*raw_factor,
                                'nominal_coverage':coverage(base,sensors),
                                'train_risk_objective':mtrain.objective,
                                'holdout_risk_objective':mhold.objective,
                                'train_mean':mtrain.mean_coverage,'train_lower_quartile':mtrain.lower_tail_coverage,
                                'train_worst':mtrain.worst_coverage,
                                'holdout_mean':mhold.mean_coverage,
                                'holdout_lower_quartile':mhold.lower_tail_coverage,
                                'holdout_worst':mhold.worst_coverage,
                                'holdout_regret_to_lookahead_oracle':m_test.objective-mhold.objective})
        for method in methods:
            chosen=[r for r in records if r['topology']==name and r['method']==method]
            sums.append({'topology':name,'method':method,'runs':len(chosen),
                         'mean_holdout_risk':statistics.mean(r['holdout_risk_objective'] for r in chosen),
                         'sd_holdout_risk':statistics.stdev(r['holdout_risk_objective'] for r in chosen),
                         'mean_holdout_lower_quartile':statistics.mean(r['holdout_lower_quartile'] for r in chosen),
                         'mean_holdout_worst':statistics.mean(r['holdout_worst'] for r in chosen),
                         'mean_holdout_coverage':statistics.mean(r['holdout_mean'] for r in chosen),
                         'mean_train_risk':statistics.mean(r['train_risk_objective'] for r in chosen),
                         'mean_nominal_coverage':statistics.mean(r['nominal_coverage'] for r in chosen),
                         'candidate_evaluations_per_run':chosen[0]['objective_candidate_evaluations'],
                         'raw_scenario_calls_per_run':chosen[0]['optimisation_scenario_coverage_calls']})
        for left,right in [('GA_risk','GA_nominal'),('GA_risk','GA_nominal_costmatched'),
                           ('BPSO_risk','BPSO_nominal'),('BPSO_risk','BPSO_nominal_costmatched'),
                           ('GA_risk','BPSO_risk'),('GA_risk','random_risk')]:
            by={(r['method'],r['seed']):r for r in records if r['topology']==name}
            diffs=[by[(left,seed)]['holdout_risk_objective']-by[(right,seed)]['holdout_risk_objective']
                   for seed in range(a.seed_start,a.seed_start+a.runs)]
            avg,lo,hi=paired_seed_bootstrap(diffs,seed=a.seed_start+topo_idx*300+len(deltas),reps=a.bootstrap)
            deltas.append({'topology':name,'left':left,'right':right,'mean_difference':avg,
                           'bootstrap_95_low':lo,'bootstrap_95_high':hi,
                           'seeds':a.runs,'bootstrap_reps':a.bootstrap})
        print(f'{name:11} train risk oracle {m_train.objective:.3f} held-out lookahead oracle {m_test.objective:.3f}')
    write_csv(out/'runs.csv',records);write_csv(out/'summary.csv',sums)
    write_csv(out/'oracle_references.csv',refs);write_csv(out/'event_catalogue.csv',event_rows)
    write_csv(out/'paired_bootstrap.csv',deltas)
    # Plots display held-out values, with equal event weight and fixed event set.
    fig,ax=plt.subplots(figsize=(10,5))
    labels=['GA_risk','GA_nominal','GA_nominal_costmatched','BPSO_risk',
            'BPSO_nominal','BPSO_nominal_costmatched','random_risk']
    for name in a.topologies:
        vals={r['method']:r['mean_holdout_risk'] for r in sums if r['topology']==name}
        ax.plot(range(len(labels)),[vals[l] for l in labels],marker='o',label=name)
    ax.set_xticks(range(len(labels)));ax.set_xticklabels(labels,rotation=28,ha='right',fontsize=8)
    ax.set_ylabel('Held-out mean/tail weighted coverage (simulated)')
    ax.set_title('E22 predeployment: held-out simulated disruption robustness')
    ax.legend();ax.grid(alpha=.2);fig.tight_layout();fig.savefig(out/'holdout_risk_comparison.png',dpi=160);plt.close(fig)
    meta={'experiment':'E22 predeployment risk-aware placement','algorithmic_budget':a.evaluations,
          'population':a.population_size,'runs_per_method_per_topology':a.runs,
          'methods':methods,'source_data':'Internet Topology Zoo derived connectivity only',
          'failure_probabilities':'none; deliberately uniform training/holdout scenario weights',
          'train_scenarios_per_topology':6,'holdout_scenarios_per_topology':8,
          'score':'0.65*mean_scenario_coverage + 0.35*mean_of_worst_25_percent_scenarios',
          'split_rule':'Train=nominal,3 E20 high-usage link cuts,2 E21 single bridges; holdout=3 E20 uniform link cuts,2 E20 route shifts,2 E21 two-link cuts,1 E21 three-link cascade',
          'nominal_costmatched_budget':a.evaluations*6,
          'fairness_caveat':'Risk search uses 6 scenario coverage calls per fitness evaluation; nominal fitness one; compare costmatched controls separately. Holdout metrics are post-hoc and excluded from optimisation budget.',
          'event_seed':a.event_seed,'seed_start':a.seed_start,'paths_per_pair':a.paths_per_pair,
          'bootstrap_reps':a.bootstrap,'topologies':topologies,
          'run_count':len(records), 'optimization_scenario_calls':sum(r['optimisation_scenario_coverage_calls'] for r in records),
          'hypothetical_only':True,'physical_network_measurements':False}
    meta['output_sha256']={filename:hashlib.sha256((out/filename).read_bytes()).hexdigest()
                           for filename in ('runs.csv','summary.csv','oracle_references.csv',
                                            'event_catalogue.csv','paired_bootstrap.csv',
                                            'holdout_risk_comparison.png')}
    (out/'manifest.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    print(f'E22 complete: {len(records)} stochastic runs; {meta["optimization_scenario_calls"]:,} scenario coverage calculations.')
    print('Outputs:',out)
    return out

if __name__=='__main__': execute()
