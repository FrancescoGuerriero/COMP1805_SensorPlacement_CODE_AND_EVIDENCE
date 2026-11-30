#!/usr/bin/env python3
"""E21: bridge and cascading link cuts, with connectivity-aware recovery.

Historical topology edges only; simulated entries/targets, link cuts, routing,
weights, reconfiguration and IDS coverage. The score is *unconditionally*
monitored original demand, NOT conditional coverage among connected pairs.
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

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS
from run_e20_topology_disruption import solve,paired_seed_bootstrap,write_csv
from sensorplacement.topology import load_topology,lookup_nodes
from sensorplacement.scenario import build_scenario,coverage
from sensorplacement.partition_failures import make_events
from sensorplacement.baselines import exhaustive_optimum,greedy_placement

METHODS=('GA','BPSO','random_search')


def execute(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--topologies',nargs='+',choices=list(SCENARIOS),default=list(SCENARIOS))
    p.add_argument('--runs',type=int,default=20)
    p.add_argument('--evaluations',type=int,default=100)
    p.add_argument('--population-size',type=int,default=20)
    p.add_argument('--paths-per-pair',type=int,default=12)
    p.add_argument('--bridge-count',type=int,default=2)
    p.add_argument('--cascade-pairs',type=int,default=2)
    p.add_argument('--triple-count',type=int,default=1)
    p.add_argument('--oracle-limit',type=int,default=5000)
    p.add_argument('--seed-start',type=int,default=82100)
    p.add_argument('--bootstrap',type=int,default=1000)
    p.add_argument('--output-root',type=Path,default=ROOT/'results/E21_partition_cascades')
    a=p.parse_args(argv)
    if a.runs<2 or a.evaluations<a.population_size or a.population_size<3 or a.bootstrap<100:
        raise ValueError('Invalid run/budget/population/bootstrap arguments')
    if min(a.bridge_count,a.cascade_pairs,a.triple_count)<0 or a.paths_per_pair<1:
        raise ValueError('Invalid event/path-count arguments')
    if a.oracle_limit<1 or not a.topologies or len(set(a.topologies))!=len(a.topologies):
        raise ValueError('Invalid topologies or oracle limit')

    out=a.output_root;out.mkdir(parents=True,exist_ok=True)
    events=[]; runs=[]; deterministic=[]; references=[]; topology_meta=[]
    for tindex,name in enumerate(a.topologies):
        source=ROOT/'data/topologies'/f'{name}_derived.json'
        graph,_=load_topology(source)
        spec=SCENARIOS[name]
        entry=lookup_nodes(graph,spec['entries'])
        targets=lookup_nodes(graph,spec['targets'])
        original=build_scenario(graph,entry,targets,spec['k'],a.paths_per_pair)
        combos=math.comb(len(original.eligible),original.sensor_budget)
        if combos>a.oracle_limit:raise ValueError(f'{name}: exact search requires {combos} placements')
        planned=make_events(graph,original,paths_per_pair=a.paths_per_pair,
                            bridge_count=a.bridge_count,cascade_pairs=a.cascade_pairs,
                            triple_count=a.triple_count)
        oracle_initial=exhaustive_optimum(original,max_combinations=a.oracle_limit)
        greedy_initial,_=greedy_placement(original)
        references.append({'topology':name,'oracle_original_demand':oracle_initial.weighted_coverage,
                           'oracle_evaluations':oracle_initial.evaluations,
                           'greedy_original_demand':greedy_initial.weighted_coverage,
                           'greedy_evaluations':greedy_initial.evaluations,
                           'feasible_placements':combos})
        topology_meta.append({'topology':name,'source_file':str(source.relative_to(ROOT)),
                              'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                              'nodes':graph.number_of_nodes(),'edges':graph.number_of_edges(),
                              'entries':list(entry),'targets':list(targets),
                              'eligible':len(original.eligible),'sensor_budget':original.sensor_budget,
                              'total_demand_pairs':len(entry)*len(targets),
                              'event_count':len(planned)})
        initial_solutions={(method,seed):solve(original,method,seed,a.evaluations,a.population_size)
                           for method in METHODS for seed in range(a.seed_start,a.seed_start+a.runs)}
        for event_index,event in enumerate(planned):
            scenario=event.scenario
            oracle=exhaustive_optimum(scenario,max_combinations=a.oracle_limit)
            greedy,_=greedy_placement(scenario)
            reach=event.reachability
            static_greedy=coverage(scenario,greedy_initial.sensors)
            if oracle.weighted_coverage>reach+1e-10 or greedy.weighted_coverage>oracle.weighted_coverage+1e-10:
                raise AssertionError('Exact/reachability bound violated')
            events.append({'topology':name,'event_id':event.event_id,'event_type':event.kind,
                           'removed_links_json':json.dumps(event.removed_links),
                           'link_count':len(event.removed_links),
                           'reached_pairs_each_step_json':json.dumps(event.reachability_after_each_link),
                           'component_counts_each_step_json':json.dumps(event.components_after_each_link),
                           'total_pairs':event.total_pairs,'reachable_pairs':event.reachable_pairs,
                           'unreachable_pairs':event.total_pairs-event.reachable_pairs,
                           'reachable_demand_fraction':reach,'component_count':event.components,
                           'largest_component_fraction':event.largest_component_share,
                           'post_paths':len(scenario.paths),'path_sha256':event.path_sha256,
                           'oracle_monitored_demand':oracle.weighted_coverage,
                           'oracle_given_reachable_coverage':oracle.weighted_coverage/reach if reach else 0,
                           'oracle_placements_checked':oracle.evaluations})
            deterministic.append({'topology':name,'event_id':event.event_id,
                                  'reachable_demand_fraction':reach,
                                  'pre_event_greedy_after_cut':static_greedy,
                                  'post_event_greedy':greedy.weighted_coverage,
                                  'post_event_exact_oracle':oracle.weighted_coverage,
                                  'post_greedy_evaluations':greedy.evaluations,
                                  'post_exact_evaluations':oracle.evaluations})
            for seed in range(a.seed_start,a.seed_start+a.runs):
                adapted_seed=seed+2_100_000+event_index*10_000+tindex*100_000
                for method in METHODS:
                    original_solution=initial_solutions[(method,seed)]
                    restarted=solve(scenario,method,adapted_seed,a.evaluations,a.population_size)
                    frozen=coverage(scenario,original_solution.sensors)
                    adapted=restarted.weighted_coverage
                    safe=max(frozen,adapted)
                    if not all(-1e-10<=v<=oracle.weighted_coverage+1e-10 for v in (frozen,adapted,safe)):
                        raise AssertionError('Score exceeds oracle or is negative')
                    runs.append({'topology':name,'event_id':event.event_id,'event_type':event.kind,
                                 'algorithm':method,'seed':seed,'adapted_seed':adapted_seed,
                                 'sensor_budget':scenario.sensor_budget,
                                 'original_sensors':'|'.join(original_solution.sensors),
                                 'restarted_sensors':'|'.join(restarted.sensors),
                                 'reachable_pairs':event.reachable_pairs,'total_pairs':event.total_pairs,
                                 'unreachable_demand':1-reach,
                                 'reachable_demand':reach,
                                 'frozen_monitored_demand':frozen,
                                 'restart_monitored_demand':adapted,
                                 'safe_monitored_demand':safe,
                                 'frozen_given_reachable':frozen/reach if reach else 0,
                                 'safe_given_reachable':safe/reach if reach else 0,
                                 'reachable_but_unmonitored_frozen':reach-frozen,
                                 'reachable_but_unmonitored_safe':reach-safe,
                                 'restart_gain':adapted-frozen,
                                 'safe_gain':safe-frozen,
                                 'adopt_restart':int(adapted>frozen+1e-12),
                                 'oracle_monitored_demand':oracle.weighted_coverage,
                                 'oracle_gap_safe':oracle.weighted_coverage-safe,
                                 'initial_optimisation_evaluations':original_solution.evaluations,
                                 'additional_restart_optimisation_evaluations':restarted.evaluations,
                                 'frozen_post_event_evaluations':0,
                                 'incumbent_assessment_evaluations':1})
            print(f'{name:<11} {event.event_id:<10} {event.kind:<19} '
                  f'pairs={event.reachable_pairs}/{event.total_pairs} components={event.components} '
                  f'oracle_demand={oracle.weighted_coverage:.1%}',flush=True)

    summary=[];paired=[]
    grouped=defaultdict(list)
    for r in runs:
        grouped[(r['topology'],r['event_type'],r['algorithm'])].append(r)
    for i,((topology,kind,algorithm),rows) in enumerate(sorted(grouped.items())):
        seeds=sorted({r['seed'] for r in rows})
        differences=[statistics.mean(r['safe_gain'] for r in rows if r['seed']==seed) for seed in seeds]
        mean,lo,hi=paired_seed_bootstrap(differences,seed=9400+i+a.seed_start,reps=a.bootstrap)
        restart_differences=[statistics.mean(r['restart_gain'] for r in rows if r['seed']==seed) for seed in seeds]
        r_mean,r_lo,r_hi=paired_seed_bootstrap(restart_differences,seed=10400+i+a.seed_start,reps=a.bootstrap)
        summary.append({'topology':topology,'event_type':kind,'algorithm':algorithm,
                        'seeds':len(seeds),'events':len({r['event_id'] for r in rows}),
                        'mean_reachable_demand':statistics.mean(r['reachable_demand'] for r in rows),
                        'mean_unreachable_demand':statistics.mean(r['unreachable_demand'] for r in rows),
                        'mean_frozen_monitored_demand':statistics.mean(r['frozen_monitored_demand'] for r in rows),
                        'mean_restarted_monitored_demand':statistics.mean(r['restart_monitored_demand'] for r in rows),
                        'mean_safe_monitored_demand':statistics.mean(r['safe_monitored_demand'] for r in rows),
                        'mean_frozen_given_reachable':statistics.mean(r['frozen_given_reachable'] for r in rows),
                        'mean_safe_given_reachable':statistics.mean(r['safe_given_reachable'] for r in rows),
                        'mean_oracle_demand':statistics.mean(r['oracle_monitored_demand'] for r in rows),
                        'mean_safe_oracle_gap':statistics.mean(r['oracle_gap_safe'] for r in rows),
                        'mean_safe_gain':mean,'mean_restart_gain':r_mean,
                        'safeguard_adoption_fraction':statistics.mean(r['adopt_restart'] for r in rows),
                        'safe_gain_ci_low':lo,'safe_gain_ci_high':hi,
                        'restart_gain_ci_low':r_lo,'restart_gain_ci_high':r_hi,
                        'bootstrap_unit':'independent optimizer seed; event set fixed'})
        paired.append({'topology':topology,'event_type':kind,'algorithm':algorithm,
                       'safe_gain':mean,'ci_low':lo,'ci_high':hi,
                       'restart_gain':r_mean,'restart_ci_low':r_lo,'restart_ci_high':r_hi,
                       'independent_seeds':len(seeds),'events_fixed':len({r['event_id'] for r in rows})})

    for name,rows in [('runs.csv',runs),('events.csv',events),('deterministic_references.csv',deterministic),
                      ('original_references.csv',references),('summary.csv',summary),('paired_bootstrap.csv',paired)]:
        write_csv(out/name,rows)

    fig,axs=plt.subplots(1,len(a.topologies),figsize=(5.5*len(a.topologies),4.7),squeeze=False)
    for ax,name in zip(axs[0],a.topologies):
        keys=['single_bridge','two_link_cascade','three_link_cascade']
        positions=list(range(len(keys))); w=.20
        for idx,(method,keylabel) in enumerate([('GA','GA'),('BPSO','BPSO'),('random_search','Random')]):
            vals=[next(r for r in summary if r['topology']==name and r['event_type']==k and r['algorithm']==method)['mean_safe_monitored_demand']*100 for k in keys]
            ax.bar([x+(idx-1)*w for x in positions],vals,width=w,label=keylabel)
        reach=[next(r for r in summary if r['topology']==name and r['event_type']==k)['mean_reachable_demand']*100 for k in keys]
        ax.plot(positions,reach,'kD--',label='Maximum reachable demand',linewidth=1.25)
        ax.set_xticks(positions,['Bridge','2-link cut','3-link cascade'])
        ax.set_ylim(0,101);ax.set_ylabel('Fraction of ORIGINAL demand monitored (%)')
        ax.grid(axis='y',alpha=.2);ax.set_title(name)
    axs[0][-1].legend(bbox_to_anchor=(1.02,1),loc='upper left',fontsize=8)
    fig.suptitle('E21: safeguarded reoptimisation under network partitions; reachability is an upper bound')
    fig.tight_layout();fig.savefig(out/'partition_recovery.png',dpi=170,bbox_inches='tight');plt.close(fig)

    manifest={'experiment':'E21 connectivity-aware bridge and multi-link cascading failure simulation',
              'topology_source':'Internet Topology Zoo (historical simple undirected graphs)',
              'assumptions':'Entry/target roles, route weights and failure scenarios are simulated, not operational network logs',
              'demand_denominator':'Fixed original equal importance of every entry-target pair. Disconnected pairs contribute 0. Conditional coverage among connected pairs reported separately.',
              'event_selection':'Top single bridges by disconnected demand, top nonbridge dual cuts by disconnected demand, third link chosen for extra disruption; deterministic tie-breaking. Selection excludes optimiser results.',
              'event_scope':'2-link cut consists of two originally nonbridge edges, each singly harmless for whole-graph connectivity; together cause a partition. 3-link event extends one of these cuts.',
              'post_event_safeguard':'adopt restart iff its post-event monitored demand exceeds frozen placement; extra optimisation budget applies; safeguard cannot restore disconnected demands',
              'bootstrap_scope':'paired seed-level bootstrap; fixed selected event scenarios; no sampling of field failures',
              'topologies':topology_meta,'names':a.topologies,'runs':a.runs,'evaluations':a.evaluations,
              'population_size':a.population_size,'paths_per_pair':a.paths_per_pair,
              'bridge_count':a.bridge_count,'cascade_pairs':a.cascade_pairs,'triple_count':a.triple_count,
              'seed_start':a.seed_start,'oracle_limit':a.oracle_limit,'bootstrap_replicates':a.bootstrap,
              'total_events':len(events),'unique_original_stochastic_runs':len(a.topologies)*len(METHODS)*a.runs,
              'post_event_stochastic_runs':len(runs),
              'total_stochastic_fitness_evaluations':(len(a.topologies)*len(METHODS)*a.runs+len(runs))*a.evaluations,
              'additional_incumbent_assessments':len(runs),
              'output_sha256':{fn:hashlib.sha256((out/fn).read_bytes()).hexdigest()
                               for fn in ('runs.csv','events.csv','summary.csv','paired_bootstrap.csv','deterministic_references.csv','original_references.csv')}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(f"E21 complete: {len(events)} partition events, {len(runs)} adaptive runs, "
          f"{manifest['total_stochastic_fitness_evaluations']:,} optimisation evaluations",flush=True)
    print('Output:',out,flush=True)
    return manifest


if __name__=='__main__':
    execute()
