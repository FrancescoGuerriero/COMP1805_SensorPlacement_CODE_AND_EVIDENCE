#!/usr/bin/env python3
"""E20: link-outage and route-shift recovery of fixed vs re-optimised sensors.

Real network edges: Internet Topology Zoo. Assumed attacks, outages, routes and
weights: synthetic. A post-event adaptive solve spends an ADDITIONAL evaluation
budget; the frozen placement spends zero post-event optimisation evaluations.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from random import Random
import statistics
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS  # noqa: E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402
from sensorplacement.scenario import build_scenario, coverage  # noqa: E402
from sensorplacement.topology_disruption import build_disruptions, path_digest  # noqa: E402
from sensorplacement.baselines import greedy_placement, exhaustive_optimum, random_search  # noqa: E402
from sensorplacement.bpso import BPSOConfig, binary_pso  # noqa: E402
from sensorplacement.ga import GAConfig, genetic_algorithm  # noqa: E402


def write_csv(path: Path, rows: list[dict]):
    if not rows:
        raise ValueError(f'Cannot write empty rows to {path}')
    with path.open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def qpercentile(values, q):
    values=sorted(values)
    p=(len(values)-1)*q
    i=int(p)
    frac=p-i
    return values[i]*(1-frac)+values[min(len(values)-1,i+1)]*frac


def paired_seed_bootstrap(seed_differences: list[float], *, seed: int, reps: int=1000):
    """Bootstrap independent algorithm seeds; events stay clustered by seed."""
    if len(seed_differences)<2 or reps<100:
        raise ValueError('Need >=2 seeds, >=100 bootstrap replicates')
    rng=Random(seed)
    n=len(seed_differences)
    means=[sum(seed_differences[rng.randrange(n)] for _ in range(n))/n for _ in range(reps)]
    return statistics.mean(seed_differences),qpercentile(means,.025),qpercentile(means,.975)


def solve(scenario, method, seed, evals, population):
    if method=='GA':
        result=genetic_algorithm(scenario,seed=seed,
                   config=GAConfig(population_size=population,evaluation_budget=evals)).result
    elif method=='BPSO':
        result=binary_pso(scenario,seed=seed,
                   config=BPSOConfig(swarm_size=population,evaluation_budget=evals)).result
    elif method=='random_search':
        result=random_search(scenario,seed=seed,evaluations=evals)
    else:
        raise ValueError(method)
    if result.evaluations!=evals or len(result.sensors)!=scenario.sensor_budget:
        raise AssertionError('Budget or sensor-count violation')
    return result


def execute(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--topologies',nargs='+',choices=list(SCENARIOS),default=list(SCENARIOS))
    p.add_argument('--runs',type=int,default=20)
    p.add_argument('--evaluations',type=int,default=100)
    p.add_argument('--population-size',type=int,default=20)
    p.add_argument('--paths-per-pair',type=int,default=12)
    p.add_argument('--high-usage-links',type=int,default=3)
    p.add_argument('--uniform-links',type=int,default=3)
    p.add_argument('--route-skips',type=int,nargs='+',default=[1,3])
    p.add_argument('--seed-start',type=int,default=62000)
    p.add_argument('--event-seed',type=int,default=72020)
    p.add_argument('--oracle-limit',type=int,default=5000)
    p.add_argument('--bootstrap',type=int,default=1000)
    p.add_argument('--output-root',type=Path,default=ROOT/'results/E20_topology_disruption')
    a=p.parse_args(argv)
    if a.runs<2 or a.evaluations<a.population_size or a.population_size<3 or a.paths_per_pair<1:
        raise ValueError('Invalid runs, budget, population or path cap')
    if not a.route_skips or a.high_usage_links<1 or a.uniform_links<0 or a.bootstrap<100:
        raise ValueError('Invalid event or bootstrap arguments')
    if len(set(a.route_skips))!=len(a.route_skips) or any(x<1 for x in a.route_skips):
        raise ValueError('route-skips must be unique positive integers')
    if a.oracle_limit<1 or not a.topologies or len(set(a.topologies))!=len(a.topologies):
        raise ValueError('Invalid topologies or exact limit')

    out=a.output_root
    out.mkdir(parents=True,exist_ok=True)
    event_rows=[]
    all_runs=[]
    deterministic=[]
    meta=[]
    methods=('GA','BPSO','random_search')

    for topo_index,name in enumerate(a.topologies):
        path=ROOT/'data/topologies'/f'{name}_derived.json'
        graph,_=load_topology(path)
        spec=SCENARIOS[name]
        entries=lookup_nodes(graph,spec['entries'])
        targets=lookup_nodes(graph,spec['targets'])
        baseline=build_scenario(graph,entries,targets,spec['k'],a.paths_per_pair)
        combos=math.comb(len(baseline.eligible),baseline.sensor_budget)
        if combos>a.oracle_limit:
            raise ValueError(f'Exact disrupted oracle for {name} needs {combos} > {a.oracle_limit}')
        disruptions=build_disruptions(graph,baseline,
                    max_paths_per_pair=a.paths_per_pair,
                    high_usage_links=a.high_usage_links,uniform_links=a.uniform_links,
                    random_seed=a.event_seed+topo_index,route_skips=tuple(a.route_skips))
        before_greedy,_=greedy_placement(baseline)
        before_exact=exhaustive_optimum(baseline,max_combinations=a.oracle_limit)
        meta.append({'topology':name,'source_file':str(path.relative_to(ROOT)),
                    'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                    'nodes':len(graph.nodes),'edges':len(graph.edges),
                    'eligible':len(baseline.eligible),'sensors':baseline.sensor_budget,
                    'placements':combos,'pre_event_paths':len(baseline.paths),
                    'pre_event_path_sha256':path_digest(baseline),
                    'pre_event_exact':before_exact.weighted_coverage,
                    'pre_event_exact_evaluations':before_exact.evaluations,
                    'pre_event_greedy':before_greedy.weighted_coverage,
                    'pre_event_greedy_evaluations':before_greedy.evaluations,
                    'event_count':len(disruptions)})
        static_cache={}
        for seed in range(a.seed_start,a.seed_start+a.runs):
            for method in methods:
                static_cache[(seed,method)]=solve(baseline,method,seed,a.evaluations,a.population_size)
        for event_index,event in enumerate(disruptions):
            scenario=event.scenario
            exact=exhaustive_optimum(scenario,max_combinations=a.oracle_limit)
            greedy,_=greedy_placement(scenario)
            static_greedy_coverage=coverage(scenario,before_greedy.sensors)
            if exact.weighted_coverage+1e-11 < greedy.weighted_coverage:
                raise AssertionError('Greedy beat exact optimum')
            event_rows.append({'topology':name,'event_id':event.event_id,
                               'event_type':event.event_type,'description':event.description,
                               'removed_link':'|'.join(event.removed_link) if event.removed_link else '',
                               'path_sha256':event.event_path_sha256,
                               'post_paths':len(scenario.paths),
                               'fallback_entry_target_pairs':event.unaffected_entry_target_pairs if event.unaffected_entry_target_pairs is not None else '',
                               'oracle_coverage':exact.weighted_coverage,
                               'oracle_placement':'|'.join(exact.sensors),
                               'oracle_evaluations':exact.evaluations,
                               'greedy_coverage':greedy.weighted_coverage,
                               'greedy_evaluations':greedy.evaluations,
                               'static_greedy_coverage':static_greedy_coverage,
                               'static_greedy_placement':'|'.join(before_greedy.sensors),
                               'adaptive_greedy_placement':'|'.join(greedy.sensors)})
            deterministic.append({'topology':name,'event_id':event.event_id,
                                  'static_greedy':static_greedy_coverage,
                                  'adapted_greedy':greedy.weighted_coverage,
                                  'greedy_gain':greedy.weighted_coverage-static_greedy_coverage,
                                  'greedy_initial_evaluations':before_greedy.evaluations,
                                  'greedy_additional_evaluations':greedy.evaluations,
                                  'exact_oracle':exact.weighted_coverage,
                                  'exact_oracle_evaluations':exact.evaluations})
            for seed in range(a.seed_start,a.seed_start+a.runs):
                adaptive_seed=seed+1_000_000+event_index*10_000+topo_index*100_000
                for method in methods:
                    frozen=static_cache[(seed,method)]
                    adapted=solve(scenario,method,adaptive_seed,a.evaluations,a.population_size)
                    static_score=coverage(scenario,frozen.sensors)
                    adaptive_score=adapted.weighted_coverage
                    if not (0<=static_score<=1+1e-9 and
                            0<=adaptive_score<=exact.weighted_coverage+1e-9):
                        raise AssertionError('Out-of-range or above-oracle score')
                    if static_score>exact.weighted_coverage+1e-9:
                        raise AssertionError('Static beat exact post-event optimum')
                    safe_score=max(static_score,adaptive_score)
                    adopt=int(adaptive_score>static_score+1e-12)
                    all_runs.append({'topology':name,'event_id':event.event_id,
                                     'event_type':event.event_type,'seed':seed,
                                     'adaptive_seed':adaptive_seed,'algorithm':method,
                                     'sensor_budget':scenario.sensor_budget,
                                     'baseline_sensors':'|'.join(frozen.sensors),
                                     'adaptive_sensors':'|'.join(adapted.sensors),
                                     'baseline_coverage':frozen.weighted_coverage,
                                     'post_static_coverage':static_score,
                                     'post_adaptive_coverage':adaptive_score,
                                     'adaptation_gain':adaptive_score-static_score,
                                     'post_safe_coverage':safe_score,
                                     'safe_adaptation_gain':safe_score-static_score,
                                     'adopt_adaptive':adopt,
                                     'post_oracle_coverage':exact.weighted_coverage,
                                     'static_oracle_gap':exact.weighted_coverage-static_score,
                                     'adaptive_oracle_gap':exact.weighted_coverage-adaptive_score,
                                     'pre_event_evaluations':frozen.evaluations,
                                     'post_static_optimisation_evaluations':0,
                                     'post_adaptive_optimisation_evaluations':adapted.evaluations,
                                     'post_safe_incumbent_assessment_evaluations':1})
            print(f'{name:12s} {event.event_id:16s}: exact {exact.weighted_coverage:.2%}, '
                  f'greedy {greedy.weighted_coverage:.2%}, '
                  f'post-link paths {len(scenario.paths)}',flush=True)

    grouped=defaultdict(list)
    for r in all_runs:
        grouped[(r['topology'],r['event_type'],r['algorithm'])].append(r)
    summary=[]
    paired=[]
    for key,rows in sorted(grouped.items()):
        topology,kind,method=key
        static=[r['post_static_coverage'] for r in rows]
        adapted=[r['post_adaptive_coverage'] for r in rows]
        distinct_seeds=sorted(set(int(r['seed']) for r in rows))
        within_seed=[statistics.mean(float(r['adaptation_gain']) for r in rows if r['seed']==s)
                     for s in distinct_seeds]
        delta,ci_low,ci_high=paired_seed_bootstrap(within_seed,
                              seed=38001+a.seed_start+len(summary),reps=a.bootstrap)
        exact=[r['post_oracle_coverage'] for r in rows]
        safe=[r['post_safe_coverage'] for r in rows]
        safe_seed=[statistics.mean(float(r['safe_adaptation_gain']) for r in rows if r['seed']==s)
                   for s in distinct_seeds]
        safe_delta,safe_lo,safe_hi=paired_seed_bootstrap(safe_seed,
                              seed=48001+a.seed_start+len(summary),reps=a.bootstrap)
        summary.append({'topology':topology,'event_type':kind,'algorithm':method,
                        'runs':len(distinct_seeds),'events':len(set(r['event_id'] for r in rows)),
                        'evaluations_per_initial_run':a.evaluations,
                        'additional_evaluations_per_adaptive_run':a.evaluations,
                        'mean_static_coverage':statistics.mean(static),
                        'mean_adaptive_coverage':statistics.mean(adapted),
                        'mean_safe_coverage':statistics.mean(safe),
                        'mean_safe_adaptation_gain':safe_delta,
                        'mean_adopt_fraction':statistics.mean(r['adopt_adaptive'] for r in rows),
                        'mean_oracle_coverage':statistics.mean(exact),
                        'mean_adaptation_gain':delta,
                        'mean_static_oracle_gap':statistics.mean(r['static_oracle_gap'] for r in rows),
                        'mean_adaptive_oracle_gap':statistics.mean(r['adaptive_oracle_gap'] for r in rows),
                        'mean_safe_oracle_gap':statistics.mean(r['post_oracle_coverage']-r['post_safe_coverage'] for r in rows),
                        'gain_bootstrap_low':ci_low,'gain_bootstrap_high':ci_high,
                        'safe_gain_bootstrap_low':safe_lo,'safe_gain_bootstrap_high':safe_hi,
                        'uncertainty_scope':'seed-level bootstrap conditional on fixed event set'})
        paired.append({'topology':topology,'event_type':kind,'algorithm':method,
                       'mean_adaptation_gain':delta,'ci_low':ci_low,'ci_high':ci_high,
                       'mean_safe_gain':safe_delta,'safe_ci_low':safe_lo,'safe_ci_high':safe_hi,
                       'runs':len(distinct_seeds),'event_count':len(set(r['event_id'] for r in rows)),
                       'bootstrap_replicates':a.bootstrap})

    write_csv(out/'runs.csv',all_runs)
    write_csv(out/'events.csv',event_rows)
    write_csv(out/'deterministic_references.csv',deterministic)
    write_csv(out/'summary.csv',summary)
    write_csv(out/'paired_bootstrap.csv',paired)
    fig,axs=plt.subplots(1,len(a.topologies),figsize=(5.2*len(a.topologies),4.7),squeeze=False)
    for axis,name in zip(axs[0],a.topologies):
        for method,marker in [('GA','o'),('BPSO','s'),('random_search','^')]:
            for etype,style in [('nonbridge_link_failure','-'),('attack_route_shift','--')]:
                row=next(r for r in summary if r['topology']==name and r['algorithm']==method and r['event_type']==etype)
                axis.plot([0,1,2],[100*row['mean_static_coverage'],100*row['mean_adaptive_coverage'],100*row['mean_safe_coverage']],
                          linestyle=style,marker=marker,label=f'{method}: {"outage" if style=="-" else "route"}')
        axis.set_xticks([0,1,2],['Frozen\nplacement','Fresh\nre-optimisation','Safeguarded\nadoption'])
        axis.set_ylabel('Mean simulated weighted path coverage (%)')
        axis.set_title(name)
        axis.set_ylim(0,101)
        axis.grid(alpha=.2)
    axs[0][-1].legend(loc='center left',bbox_to_anchor=(1.02,.5),fontsize=7)
    fig.suptitle('E20: pre-event placements vs post-event re-optimisation (additional evaluation cost)')
    fig.tight_layout()
    fig.savefig(out/'adaptive_recovery.png',dpi=175,bbox_inches='tight')
    plt.close(fig)
    manifest={'experiment':'E20 failure and route shift: fixed placement versus fresh reoptimisation',
              'topology_source':'Internet Topology Zoo (derived simple graphs)',
              'security_assumptions':'Simulated entry/target roles, route selection, weights and disruption events; no measured provider failures or IDS alerts',
              'failure_sampling':f'Pre-declared {a.high_usage_links} high simulated route-usage nonbridge links + up to {a.uniform_links} uniformly sampled other nonbridge links per network; bridges explicitly excluded',
              'route_shift':'Skip the first 1 or 3 shortest paths per entry-target pair; fallback when no alternative paths; physically unchanged graph',
              'optimisation':f'GA/BPSO/random initial placement with {a.evaluations} evaluations and {a.evaluations} additional evaluations after event; fresh restart, not warm-start',
              'budget_caveat':'Frozen placement spends 0 post-event optimisation evaluations (plus 1 post-event coverage assessment). Restart adaptive spends extra evaluation budget; safeguarded adoption requires 1 incumbent assessment and uses the better of incumbent and restart. Greedy/exact costs tracked separately, not budget-matched.',
              'bootstrap_scope':'Independent seed-level paired bootstrap; disruption event set fixed, not sampled from measured network failures',
              'topologies':meta,'topology_names':a.topologies,'seed_start':a.seed_start,
              'runs_per_topology_method':a.runs,'evaluations_per_initial_run':a.evaluations,
              'evaluations_per_adaptation_run':a.evaluations,
              'population_size':a.population_size,'paths_per_pair':a.paths_per_pair,
              'high_usage_links':a.high_usage_links,'uniform_links':a.uniform_links,
              'route_skips':a.route_skips,'event_seed':a.event_seed,
              'bootstrap_repetitions':a.bootstrap,'oracle_limit':a.oracle_limit,
              'unique_baseline_optimisation_runs':len(a.topologies)*len(methods)*a.runs,
              'adaptive_optimisation_runs':len(all_runs),
              'total_stochastic_objective_evaluations':(len(a.topologies)*len(methods)*a.runs+len(all_runs))*a.evaluations,
              'number_of_event_scenarios':len(event_rows),
              'additional_incumbent_assessments_not_in_stochastic_optimisation_budget':len(all_runs),
              'output_sha256':{fn:hashlib.sha256((out/fn).read_bytes()).hexdigest() for fn in
                 ('runs.csv','events.csv','summary.csv','deterministic_references.csv','paired_bootstrap.csv')}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(f"E20 finished: {manifest['number_of_event_scenarios']} event scenarios, "
          f"{manifest['unique_baseline_optimisation_runs']} baseline stochastic runs, "
          f"{manifest['adaptive_optimisation_runs']} post-event stochastic runs, "
          f"{manifest['total_stochastic_objective_evaluations']:,} stochastic evaluations",flush=True)
    print('Output:',out,flush=True)
    return manifest

if __name__=='__main__':
    execute()
