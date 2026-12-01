"""E07: compare methods on three *historical real topologies* with simulated paths.

For COMP1805 learning/reproducibility. No traffic or measured cyberattacks are
contained in the source graphs; entries, targets, path counts and weights are
explicitly hypothetical. This script preserves E01–E06 inputs and outputs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from sensorplacement.baselines import (  # noqa: E402
    degree_placement, exhaustive_optimum, greedy_placement, random_search
)
from sensorplacement.bpso import BPSOConfig, binary_pso  # noqa: E402
from sensorplacement.ga import GAConfig, genetic_algorithm  # noqa: E402
from sensorplacement.scenario import build_scenario  # noqa: E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402

# Entries/targets are invented roles on a documented physical topology.
# They are intentionally fixed rather than tuned after examining results.
SCENARIOS = {
    'Aarnet': {'entries': 'Sydney1,Cairns,Perth1', 'targets': 'Hobart,Darwin,Brisbane1', 'k': 3},
    'Geant2012': {'entries': 'UK,IS,PT', 'targets': 'TR,RU,GR', 'k': 2},
    'Garr201201': {'entries': 'Svizzera,Google,CA', 'targets': 'LE,PA,AQ', 'k': 2},
}


def summarise(values: list[float]) -> dict:
    if not values:
        raise ValueError('Must supply nonempty measurements')
    return {
        'mean': statistics.mean(values),
        'sample_sd': statistics.stdev(values) if len(values) > 1 else 0.0,
        'median': statistics.median(values),
        'min': min(values), 'max': max(values),
        'runs': len(values),
    }


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    with path.open('w', newline='', encoding='utf-8') as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def plot_summary(table: list[dict], output: Path) -> None:
    fig, ax = plt.subplots(figsize=(10.5, 5.5))
    labels = [x['topology'] for x in table]
    ticks = list(range(len(labels)))
    for idx, (field, legend) in enumerate([
        ('GA_mean', 'GA'), ('BPSO_mean', 'BPSO'),
        ('random_mean', 'Random search'), ('greedy', 'Greedy'), ('degree', 'Degree')
    ]):
        shift = (idx-2)*0.16
        ys = [100*x[field] for x in table]
        ax.bar([v+shift for v in ticks], ys, width=0.155, label=legend)
    ax.set_xticks(ticks, labels)
    ax.set_ylabel('Weighted simulated attack-path coverage (%)')
    ax.set_ylim(0, 101)
    ax.set_title('E07: algorithm comparison on historical network topologies')
    ax.grid(axis='y', alpha=0.2)
    ax.legend(ncol=3, fontsize=9)
    fig.text(.02, .01, 'Nodes/links: Internet Topology Zoo; security roles, routes and weights: hypothetical. Equal stochastic evaluation budgets.', fontsize=8)
    fig.tight_layout(rect=(0,.04,1,1))
    fig.savefig(output, dpi=175)
    plt.close(fig)


def plot_budget_efficiency(table: list[dict], output: Path) -> None:
    fig, ax = plt.subplots(figsize=(9,5))
    x=[r['eligible'] for r in table]
    for field, label, marker in [('GA_mean','GA','o'),('BPSO_mean','BPSO','s'),('random_mean','Random','^'),('greedy','Greedy','D')]:
        ax.plot(x,[100*r[field] for r in table], marker=marker, label=label)
    for r in table:
        ax.annotate(r['topology'], (r['eligible'],100*r['greedy']),xytext=(3,5),textcoords='offset points',fontsize=8)
    ax.set(xlabel='Eligible sensor locations',ylabel='Weighted simulated coverage (%)',title='E07: performance across graph sizes')
    ax.set_ylim(0,101)
    ax.grid(alpha=.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output,dpi=175)
    plt.close(fig)


def plot_convergence(histories: list[dict], topologies: list[str], output: Path) -> None:
    # Mean of best-so-far values over independent GA and BPSO runs.
    fig, axes = plt.subplots(len(topologies),1,figsize=(9,3.0*len(topologies)),sharex=True)
    if len(topologies)==1: axes=[axes]
    for ax,name in zip(axes,topologies):
        for method in ('GA','BPSO'):
            series: dict[int,list[float]]={}
            for h in histories:
                if h['topology']==name and h['algorithm']==method:
                    series.setdefault(h['evaluation'],[]).append(h['best_coverage'])
            xs=sorted(series)
            ax.plot(xs,[100*statistics.mean(series[x]) for x in xs],label=method)
        ax.set_ylabel(f'{name}\ncoverage (%)')
        ax.grid(alpha=.2)
        ax.legend()
    axes[-1].set_xlabel('Objective-function evaluations (including initial population)')
    fig.suptitle('E07: mean best-so-far convergence across independent runs')
    fig.tight_layout()
    fig.savefig(output,dpi=175)
    plt.close(fig)


def run(argv: list[str] | None = None) -> dict:
    parser=argparse.ArgumentParser(description='E07 larger Internet Topology Zoo experiments')
    parser.add_argument('--runs',type=int,default=30)
    parser.add_argument('--evaluations',type=int,default=100)
    parser.add_argument('--population-size',type=int,default=20)
    parser.add_argument('--swarm-size',type=int,default=20)
    parser.add_argument('--seed',type=int,default=1805)
    parser.add_argument('--max-paths-per-pair',type=int,default=8)
    parser.add_argument('--topologies',nargs='+',choices=list(SCENARIOS),default=list(SCENARIOS))
    parser.add_argument('--oracle-limit',type=int,default=2000)
    parser.add_argument('--output-root',type=Path,default=ROOT/'results'/'E07_larger_topologies')
    args=parser.parse_args(argv)
    if args.runs<2: raise ValueError('--runs must be >=2 for sample statistics')
    if args.evaluations<max(args.swarm_size,args.population_size):
        raise ValueError('Evaluation budget must cover both initial populations')
    if args.max_paths_per_pair<1: raise ValueError('Path cap must be >=1')
    ga_cfg=GAConfig(population_size=args.population_size,evaluation_budget=args.evaluations)
    bpso_cfg=BPSOConfig(swarm_size=args.swarm_size,evaluation_budget=args.evaluations)
    ga_cfg.validate();bpso_cfg.validate()
    args.output_root.mkdir(parents=True,exist_ok=True)

    all_runs=[]; all_history=[]; table=[]; manifests=[]
    for name in args.topologies:
        spec=SCENARIOS[name]
        input_path=ROOT/'data'/'topologies'/f'{name}_derived.json'
        graph,source=load_topology(input_path)
        scenario=build_scenario(graph,lookup_nodes(graph,spec['entries']),
                                lookup_nodes(graph,spec['targets']),
                                spec['k'],args.max_paths_per_pair)
        combos=math.comb(len(scenario.eligible),scenario.sensor_budget)
        greedy,greedy_trace=greedy_placement(scenario)
        degree=degree_placement(graph,scenario)
        oracle=(exhaustive_optimum(scenario,max_combinations=args.oracle_limit)
                if combos<=args.oracle_limit else None)
        out=args.output_root/name
        out.mkdir(parents=True,exist_ok=True)
        write_csv(out/'greedy_trace.csv',greedy_trace,
                  ['step','selected_node','marginal_gain','cumulative_coverage','cumulative_evaluations'])
        rows=[]; histories=[]
        for seed in range(args.seed,args.seed+args.runs):
            for method in ('GA','BPSO','random_search'):
                started=perf_counter()
                if method=='GA':
                    experiment=genetic_algorithm(scenario,seed=seed,config=ga_cfg)
                    result=experiment.result
                elif method=='BPSO':
                    experiment=binary_pso(scenario,seed=seed,config=bpso_cfg)
                    result=experiment.result
                else:
                    experiment=None
                    result=random_search(scenario,seed=seed,evaluations=args.evaluations)
                elapsed=perf_counter()-started
                assert result.evaluations==args.evaluations
                assert len(result.sensors)==spec['k']
                assert 0 <= result.weighted_coverage <= 1.000000001
                row={
                    'topology':name,'seed':seed,'algorithm':method,
                    'coverage':result.weighted_coverage,
                    'coverage_percent':100*result.weighted_coverage,
                    'evaluations':result.evaluations,
                    'runtime_seconds':elapsed,
                    'sensors':';'.join(result.sensors),
                    'exact_hit': (int(abs(result.weighted_coverage-oracle.weighted_coverage)<1e-12)
                                  if oracle else ''),
                }
                rows.append(row);all_runs.append(row)
                if experiment:
                    for event in experiment.history:
                        histories.append({
                            'topology':name,'seed':seed,'algorithm':method,
                            'evaluation':event['evaluation'],
                            'best_coverage':event['best_coverage'],
                        })
        write_csv(out/'runs.csv',rows,['topology','seed','algorithm','coverage','coverage_percent',
                                      'evaluations','runtime_seconds','sensors','exact_hit'])
        write_csv(out/'convergence.csv',histories,['topology','seed','algorithm','evaluation','best_coverage'])
        all_history.extend(histories)
        summaries={m:summarise([r['coverage'] for r in rows if r['algorithm']==m])
                   for m in ('GA','BPSO','random_search')}
        summaries_runtime={m:summarise([r['runtime_seconds'] for r in rows if r['algorithm']==m])
                           for m in ('GA','BPSO','random_search')}
        record={
            'topology':name,'nodes':graph.number_of_nodes(),'edges':graph.number_of_edges(),
            'eligible':len(scenario.eligible),'k':spec['k'],'paths':len(scenario.paths),
            'combinations':combos,'degree':degree.weighted_coverage,
            'greedy':greedy.weighted_coverage,'greedy_evaluations':greedy.evaluations,
            'GA_mean':summaries['GA']['mean'],'GA_sd':summaries['GA']['sample_sd'],
            'BPSO_mean':summaries['BPSO']['mean'],'BPSO_sd':summaries['BPSO']['sample_sd'],
            'random_mean':summaries['random_search']['mean'],
            'random_sd':summaries['random_search']['sample_sd'],
            'oracle':oracle.weighted_coverage if oracle else None,
        }
        table.append(record)
        manifest={
            'experiment':'E07 larger real topologies with synthetic security scenarios',
            'topology_name':name,'source':source,'source_file_sha256':hashlib.sha256(input_path.read_bytes()).hexdigest(),
            'nodes':graph.number_of_nodes(),'edges':graph.number_of_edges(),
            'entry_ids':scenario.entries,'entry_labels':spec['entries'],
            'target_ids':scenario.targets,'target_labels':spec['targets'],
            'eligible':len(scenario.eligible),'sensor_budget':spec['k'],
            'attack_path_count':len(scenario.paths),'path_rule':scenario.path_selection_rule,
            'weight_rule':scenario.weight_rule,'feasible_placements':combos,
            'seeds':list(range(args.seed,args.seed+args.runs)),
            'GA_config':asdict(ga_cfg),'BPSO_config':asdict(bpso_cfg),
            'equal_budget':args.evaluations,
            'evaluation_definition':'One actual scenario.coverage call, including duplicates and initial population; GA elites reuse cached score.',
            'results':summaries,'runtime_seconds':summaries_runtime,
            'greedy':asdict(greedy),'degree':asdict(degree),
            'exact_optimum':asdict(oracle) if oracle else None,
            'disclaimer':'Historic real connectivity only. All attack entry/target roles, path weights and sensor observability are hypothetical. This is not measured IDS detection accuracy.',
        }
        manifests.append(manifest)
        (out/'summary.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        print(f'{name}: nodes={record["nodes"]}, edges={record["edges"]}, eligible={record["eligible"]}, '
              f'k={record["k"]}, paths={record["paths"]}, combinations={combos:,}')
        print(f'  greedy={100*record["greedy"]:.2f}% ({record["greedy_evaluations"]} evals); '
              f'GA={100*record["GA_mean"]:.2f}% ; BPSO={100*record["BPSO_mean"]:.2f}% ; '
              f'random={100*record["random_mean"]:.2f}%')
        print(f'  exact optimum: {"not run" if oracle is None else f"{100*oracle.weighted_coverage:.2f}%"}')

    columns=['topology','nodes','edges','eligible','k','paths','combinations','degree','greedy',
             'greedy_evaluations','GA_mean','GA_sd','BPSO_mean','BPSO_sd','random_mean','random_sd','oracle']
    write_csv(args.output_root/'summary.csv',table,columns)
    write_csv(args.output_root/'runs_all.csv',all_runs,
              ['topology','seed','algorithm','coverage','coverage_percent','evaluations','runtime_seconds','sensors','exact_hit'])
    write_csv(args.output_root/'convergence_all.csv',all_history,
              ['topology','seed','algorithm','evaluation','best_coverage'])
    plot_summary(table,args.output_root/'coverage_comparison.png')
    plot_convergence(all_history,args.topologies,args.output_root/'mean_convergence.png')
    plot_budget_efficiency(table,args.output_root/'size_comparison.png')
    (args.output_root/'manifest.json').write_text(json.dumps({
        'configuration':vars(args)|{'output_root':str(args.output_root)},
        'topologies':manifests,
        'pilot_design_note':'A preliminary run using higher sensor budgets saturated GÉANT and GARR at 100% greedy coverage. Sensor budgets were reduced before the primary evaluation to avoid a trivial fully-covered objective.',
        'limitations':[
            'Real topologies but simulated entry/target roles and candidate paths.',
            'Equal stochastic evaluation budgets do not equalise algorithm runtimes.',
            'Greedy is not equal-budget; it is a deterministic coverage baseline.',
            'These networks are backbone graphs, not enterprise exploit or access-control graphs.',
            'Same integer seeds across algorithms do not generate identical random sequences.',
            'Path length weighting is hypothetical; different weighting may change solutions.',
            'Exact optimisation only attempted when feasible-combination count is below oracle limit.',
        ]},indent=2),encoding='utf-8')
    print(f'\nE07 outputs: {args.output_root}')
    return {'summary':table,'manifests':manifests}


if __name__=='__main__': run()
