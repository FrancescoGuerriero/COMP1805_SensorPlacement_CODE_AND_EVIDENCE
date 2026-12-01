#!/usr/bin/env python3
"""E15: sensor-budget and route-enumeration sensitivity on real graph connectivity.

Security roles, routes and weights are simulated. GA/BPSO/random receive equal
budgets per run. Greedy and exact enumeration have separately reported costs.
Stress scoring on a richer set of paths is post-optimisation evaluation only;
it is never fed back into GA, BPSO or random search.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
sys.path.insert(0,str(ROOT/'scripts'))
from run_e07_larger_topologies import SCENARIOS  # noqa: E402
from sensorplacement.baselines import greedy_placement, exhaustive_optimum, random_search  # noqa: E402
from sensorplacement.ga import genetic_algorithm, GAConfig  # noqa: E402
from sensorplacement.bpso import binary_pso, BPSOConfig  # noqa: E402
from sensorplacement.scenario import build_scenario, coverage  # noqa: E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402


def write_table(path:Path, rows:list[dict]) -> None:
    if not rows: raise ValueError('Missing result rows')
    with path.open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)


def evaluate_case(graph, entries, targets, topology:str, k:int, path_cap:int,
                  stress_cap:int, seed_start:int, runs:int, evaluations:int,
                  population:int, oracle_limit:int):
    scenario=build_scenario(graph, entries, targets,k,path_cap)
    stress=build_scenario(graph,entries,targets,k,stress_cap)
    greedy,_=greedy_placement(scenario)
    combos=math.comb(len(scenario.eligible),k)
    oracle=exhaustive_optimum(scenario,max_combinations=oracle_limit) if combos<=oracle_limit else None
    cfg_ga=GAConfig(population_size=population,evaluation_budget=evaluations)
    cfg_bpso=BPSOConfig(swarm_size=population,evaluation_budget=evaluations)
    records=[]
    for alg in ('GA','BPSO','random_search'):
        for seed in range(seed_start,seed_start+runs):
            if alg=='GA': r=genetic_algorithm(scenario,seed=seed,config=cfg_ga).result
            elif alg=='BPSO': r=binary_pso(scenario,seed=seed,config=cfg_bpso).result
            else: r=random_search(scenario,seed=seed,evaluations=evaluations)
            if r.evaluations!=evaluations or len(r.sensors)!=k:
                raise AssertionError('Incorrect evaluation budget or placement feasibility')
            stress_cov=coverage(stress,r.sensors)  # scored AFTER the optimiser, not in training budget
            records.append({
                'topology':topology,'sensors_allowed':k,'paths_per_pair':path_cap,
                'stress_paths_per_pair':stress_cap,'candidate_paths':len(scenario.paths),
                'stress_paths':len(stress.paths),'feasible_combinations':combos,
                'algorithm':alg,'seed':seed,'evaluations':r.evaluations,
                'coverage':r.weighted_coverage,'stress_coverage':stress_cov,
                'stress_minus_coverage':stress_cov-r.weighted_coverage,
                'exact_hit':int(abs(r.weighted_coverage-oracle.weighted_coverage)<1e-10) if oracle else '',
                'sensors':';'.join(r.sensors),
            })
    deterministic=[]
    for label,r in (('greedy',greedy),('oracle',oracle)):
        if r is None:continue
        deterministic.append({'topology':topology,'sensors_allowed':k,'paths_per_pair':path_cap,
                              'algorithm':label,'coverage':r.weighted_coverage,
                              'stress_coverage':coverage(stress,r.sensors),
                              'evaluations':r.evaluations,'sensors':';'.join(r.sensors),
                              'feasible_combinations':combos})
    return records,deterministic


def run(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--topologies',nargs='+',choices=list(SCENARIOS),default=list(SCENARIOS))
    ap.add_argument('--sensor-budgets',type=int,nargs='+',default=[1,2,4])
    ap.add_argument('--path-caps',type=int,nargs='+',default=[2,6,12])
    ap.add_argument('--stress-path-cap',type=int,default=16)
    ap.add_argument('--runs',type=int,default=15)
    ap.add_argument('--evaluations',type=int,default=100)
    ap.add_argument('--population-size',type=int,default=20)
    ap.add_argument('--seed',type=int,default=91805)
    ap.add_argument('--oracle-limit',type=int,default=2000)
    ap.add_argument('--output-root',type=Path,default=ROOT/'results/E15_scenario_stress')
    a=ap.parse_args(argv)
    if a.runs<2 or a.population_size<3 or a.evaluations<a.population_size:
        raise ValueError('Require >=2 repetitions; population >=3; evaluations >=population')
    if (len(set(a.sensor_budgets))!=len(a.sensor_budgets) or any(k<1 for k in a.sensor_budgets) or
        len(set(a.path_caps))!=len(a.path_caps) or any(c<1 for c in a.path_caps) or
        a.stress_path_cap<max(a.path_caps) or a.oracle_limit<0):
        raise ValueError('Invalid budgets/caps, duplicate values or stress cap lower than a training path cap')
    all_runs=[];determ=[];topometa=[]
    for name in a.topologies:
        spec=SCENARIOS[name]
        src=ROOT/'data/topologies'/f'{name}_derived.json'
        graph,attrs=load_topology(src)
        entries=lookup_nodes(graph,spec['entries']);targets=lookup_nodes(graph,spec['targets'])
        eligible_count=graph.number_of_nodes()-len(set(entries+targets))
        topometa.append({'name':name,'nodes':graph.number_of_nodes(),'edges':graph.number_of_edges(),
                         'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
                         'eligible_count':eligible_count,'entries':entries,'targets':targets,
                         'origin':attrs.get('source_url', 'Internet Topology Zoo derived graph')})
        for k in a.sensor_budgets:
            if k>eligible_count: raise ValueError(f'{name}: k={k} exceeds eligible locations {eligible_count}')
            for cap in a.path_caps:
                rows,det=evaluate_case(graph,entries,targets,name,k,cap,a.stress_path_cap,
                                       a.seed,a.runs,a.evaluations,a.population_size,a.oracle_limit)
                all_runs.extend(rows);determ.extend(det)
                brief=defaultdict(list)
                for r in rows: brief[r['algorithm']].append(r['coverage'])
                print(f'{name:12} k={k} cap={cap:2} combinations={math.comb(eligible_count,k):,} '
                      f'GA={statistics.mean(brief["GA"]):.3f} BPSO={statistics.mean(brief["BPSO"]):.3f} '
                      f'random={statistics.mean(brief["random_search"]):.3f} greedy={det[0]["coverage"]:.3f}')
    summaries=[]
    grouped=defaultdict(list)
    for r in all_runs:grouped[(r['topology'],r['sensors_allowed'],r['paths_per_pair'],r['algorithm'])].append(r)
    dmap={(r['topology'],r['sensors_allowed'],r['paths_per_pair'],r['algorithm']):r for r in determ}
    for (name,k,cap,alg),rows in sorted(grouped.items()):
        g=dmap[(name,k,cap,'greedy')]
        oracle=dmap.get((name,k,cap,'oracle'))
        summaries.append({'topology':name,'sensors_allowed':k,'paths_per_pair':cap,'algorithm':alg,
                          'runs':len(rows),'evaluation_budget':a.evaluations,
                          'mean_coverage':statistics.mean(r['coverage'] for r in rows),
                          'sd_coverage':statistics.stdev(r['coverage'] for r in rows),
                          'mean_stress_coverage':statistics.mean(r['stress_coverage'] for r in rows),
                          'mean_stress_change':statistics.mean(r['stress_minus_coverage'] for r in rows),
                          'greedy_coverage':g['coverage'], 'greedy_evaluations':g['evaluations'],
                          'oracle_coverage':oracle['coverage'] if oracle else '',
                          'oracle_evaluations':oracle['evaluations'] if oracle else '',
                          'exact_hits':sum(int(r['exact_hit']) for r in rows) if oracle else '',
                          'feasible_combinations':g['feasible_combinations']})
    out=a.output_root;out.mkdir(parents=True,exist_ok=True)
    write_table(out/'runs.csv',all_runs)
    write_table(out/'deterministic_references.csv',determ)
    write_table(out/'summary.csv',summaries)
    fig,axes=plt.subplots(1,len(a.topologies),figsize=(5.5*len(a.topologies),4.5),squeeze=False)
    for j,name in enumerate(a.topologies):
        ax=axes[0][j]
        for alg in ('GA','BPSO','random_search'):
            for cap in a.path_caps:
                items=sorted((x for x in summaries if x['topology']==name and x['algorithm']==alg
                              and x['paths_per_pair']==cap),key=lambda r:r['sensors_allowed'])
                ax.plot([r['sensors_allowed'] for r in items], [100*r['mean_coverage'] for r in items],
                        marker='o',label=f'{alg}, cap={cap}')
        ax.set(title=name,xlabel='Sensor budget k',ylabel='Simulated weighted coverage (%)',ylim=(0,101))
        ax.grid(alpha=.2)
    axes[0][-1].legend(loc='center left',bbox_to_anchor=(1.03,.5),fontsize=8)
    fig.suptitle('E15: effect of deployment budget and assumed candidate paths')
    fig.tight_layout()
    fig.savefig(out/'sensitivity.png',dpi=170,bbox_inches='tight')
    plt.close(fig)
    manifest={'experiment':'E15 sensor budget, candidate route count, and post-optimisation route-set stress',
              'scope':'Real historical topology connectivity; synthetic security roles/routes/weights',
              'topologies':topometa,'sensor_budgets':a.sensor_budgets,'path_caps':a.path_caps,
              'stress_path_cap':a.stress_path_cap,'runs_per_configuration':a.runs,
              'seeds':list(range(a.seed,a.seed+a.runs)),
              'evaluation_budget_per_stochastic_run':a.evaluations,
              'population_size':a.population_size,'oracle_limit':a.oracle_limit,
              'total_stochastic_runs':len(all_runs),'total_optimisation_evaluations':len(all_runs)*a.evaluations,
              'comparison_note':'GA/BPSO/random each use identical evaluation budget; greedy/exact cost documented separately',
              'stress_note':'Stress rescores selected placements on the expanded candidate path set without refitting; overlapping paths and fixed entry/target roles mean it is not independent real-world validation. Stress scoring is additional held-out evaluation not charged to optimisation budget.',
              'no_measured_ids_claims':True}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(f'E15 completed: {len(all_runs)} stochastic runs, {len(all_runs)*a.evaluations:,} optimisation evaluations.')
    print('Output:',out)
    return manifest


if __name__=='__main__':
    run()
