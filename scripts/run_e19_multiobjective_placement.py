#!/usr/bin/env python3
"""E19: multi-objective sensor count / coverage / single-failure robustness.

Runs a discrete NSGA-II-style GA against equal-budget variable-k random search,
with exact Pareto references on feasible small-to-medium instances.
Topology connectivity is historical; roles, paths and path weights are simulated.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from random import Random

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))
from run_e07_larger_topologies import SCENARIOS  # noqa:E402
from sensorplacement.baselines import greedy_placement  # noqa:E402
from sensorplacement.multiobjective import (ParetoEvaluator, clean_front, dominates,
    equivalent, exhaustive_pareto, front_coverage, hypervolume, nsga2, pareto_random_search,
    verify_against_original)  # noqa:E402
from sensorplacement.scenario import build_scenario  # noqa:E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa:E402


def write_csv(path: Path, rows: list[dict]):
    if not rows:
        raise ValueError('Missing rows')
    with path.open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def percentile(values, q):
    values = sorted(values)
    z = (len(values)-1) * q
    lo = int(z)
    frac = z-lo
    return values[lo] * (1-frac) + values[min(lo+1,len(values)-1)] * frac


def paired_bootstrap(values: list[float], *, seed: int, reps: int = 2000):
    if len(values) < 2:
        raise ValueError('At least two paired samples required')
    r = Random(seed)
    n = len(values)
    means = [sum(values[r.randrange(n)] for _ in range(n))/n for _ in range(reps)]
    return {'delta_mean': statistics.mean(values), 'ci_low': percentile(means, .025),
            'ci_high': percentile(means, .975), 'n_pairs': n,
            'bootstrap_repetitions': reps}


def _assert_oracle_upper_bound(approx, exact):
    for point in approx:
        if not any(dominates(reference, point) or equivalent(reference, point)
                   for reference in exact):
            raise AssertionError('Approximation point is not bounded by exact Pareto oracle')


def execute(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--topologies', nargs='+', choices=list(SCENARIOS), default=list(SCENARIOS))
    ap.add_argument('--max-sensors', type=int, default=3)
    ap.add_argument('--paths-per-pair', type=int, default=12)
    ap.add_argument('--runs', type=int, default=30)
    ap.add_argument('--budgets', type=int, nargs='+', default=[100,400])
    ap.add_argument('--population-size', type=int, default=20)
    ap.add_argument('--seed-start', type=int, default=51900)
    ap.add_argument('--oracle-limit', type=int, default=50000)
    ap.add_argument('--bootstrap', type=int, default=2000)
    ap.add_argument('--output-root', type=Path, default=ROOT/'results/E19_multiobjective')
    a = ap.parse_args(argv)
    if not a.topologies or a.runs < 2 or a.max_sensors < 2 or a.paths_per_pair < 1:
        raise ValueError('Invalid topology, repetitions or search-space constraints')
    if (not a.budgets or len(set(a.budgets))!=len(a.budgets) or
        min(a.budgets) < a.population_size or a.population_size < 4 or
        a.bootstrap < 100 or a.oracle_limit < 1):
        raise ValueError('Invalid budget/population/bootstrap/oracle constraints')
    out = a.output_root
    out.mkdir(parents=True, exist_ok=True)

    all_runs = []
    all_fronts = []
    exact_fronts = []
    greedy_fronts = []
    reference_meta = []
    for topology in a.topologies:
        src = ROOT/'data/topologies'/f'{topology}_derived.json'
        graph, metadata = load_topology(src)
        spec = SCENARIOS[topology]
        entries = lookup_nodes(graph, spec['entries'])
        targets = lookup_nodes(graph, spec['targets'])
        scenario = build_scenario(graph, entries, targets, sensor_budget=a.max_sensors,
                                  max_paths_per_pair=a.paths_per_pair)
        oracle = exhaustive_pareto(scenario, max_sensors=a.max_sensors,
                                   max_combinations=a.oracle_limit)
        for point in oracle.front:
            verify_against_original(scenario, point)
            exact_fronts.append({'topology':topology, **point.as_dict()})
        ref_hv = hypervolume(oracle.front, a.max_sensors)
        if ref_hv <= 0:
            raise ValueError('Oracle hypervolume zero; scenario does not distinguish robustness')
        # Greedy is a deterministic reference with its own separate scoring cost.
        evaluator = ParetoEvaluator(scenario, a.max_sensors)
        for k in range(1,a.max_sensors+1):
            greedy_scenario = replace(scenario, sensor_budget=k)
            greedy, _ = greedy_placement(greedy_scenario)
            point = evaluator.assess(greedy.sensors)
            greedy_fronts.append({'topology':topology, 'method':'nominal_greedy',
                                  'count':k, 'greedy_nominal_evaluations':greedy.evaluations,
                                  **point.as_dict()})
        meta = {'topology':topology, 'nodes':graph.number_of_nodes(),
                'edges':graph.number_of_edges(), 'eligible':len(scenario.eligible),
                'simulated_candidate_paths':len(scenario.paths),
                'source_file':str(src.relative_to(ROOT)),
                'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
                'entries':entries, 'targets':targets,
                'oracle_evaluations':oracle.evaluations,
                'oracle_coverage_subcalculations':oracle.coverage_subcalculations,
                'oracle_points':len(oracle.front), 'oracle_hypervolume':ref_hv}
        reference_meta.append(meta)

        for budget in sorted(a.budgets):
            for seed in range(a.seed_start, a.seed_start+a.runs):
                for method, fn in [('NSGA2',nsga2), ('random_search',pareto_random_search)]:
                    extra = {'population_size':a.population_size} if method=='NSGA2' else {}
                    run = fn(scenario,seed=seed,max_sensors=a.max_sensors,
                             evaluation_budget=budget,**extra)
                    if run.evaluations != budget:
                        raise AssertionError('Unequal candidate-evaluation budgets')
                    for point in run.front:
                        verify_against_original(scenario, point)
                    _assert_oracle_upper_bound(run.front, oracle.front)
                    hv = hypervolume(run.front, a.max_sensors)
                    if hv > ref_hv + 1e-9:
                        raise AssertionError('Approximation exceeded true Pareto hypervolume')
                    recall = front_coverage(run.front,oracle.front)
                    record = {'topology':topology,'algorithm':method,'budget':budget,
                              'seed':seed,'max_sensors':a.max_sensors,
                              'evaluations':run.evaluations,
                              'coverage_subcalculations':run.coverage_subcalculations,
                              'front_points':len(run.front),'oracle_front_points':len(oracle.front),
                              'hypervolume':hv,'oracle_hypervolume':ref_hv,
                              'hypervolume_ratio':hv/ref_hv,'exact_front_recall':recall}
                    all_runs.append(record)
                    for point in run.front:
                        all_fronts.append({'topology':topology,'algorithm':method,
                                           'budget':budget,'seed':seed,**point.as_dict()})
            print(f'{topology:12s} budget={budget}: '
                  f'NSGA2 HV={statistics.mean(r["hypervolume_ratio"] for r in all_runs if r["topology"]==topology and r["budget"]==budget and r["algorithm"]=="NSGA2"):.4f}; '
                  f'random HV={statistics.mean(r["hypervolume_ratio"] for r in all_runs if r["topology"]==topology and r["budget"]==budget and r["algorithm"]=="random_search"):.4f}',flush=True)

    grouped = defaultdict(list)
    paired = defaultdict(dict)
    for r in all_runs:
        key = (r['topology'],r['budget'],r['algorithm'])
        grouped[key].append(r)
        paired[(r['topology'],r['budget'],r['seed'])][r['algorithm']] = r['hypervolume_ratio']
    summary = []
    intervals = []
    for (topology,budget,algorithm),rows in sorted(grouped.items()):
        vals = [r['hypervolume_ratio'] for r in rows]
        hits = [r['exact_front_recall'] for r in rows]
        summary.append({'topology':topology,'budget':budget,'algorithm':algorithm,
                        'runs':len(rows),'mean_hv_ratio':statistics.mean(vals),
                        'sd_hv_ratio':statistics.stdev(vals),
                        'min_hv_ratio':min(vals),'max_hv_ratio':max(vals),
                        'mean_exact_front_recall':statistics.mean(hits),
                        'mean_front_points':statistics.mean(r['front_points'] for r in rows),
                        'mean_coverage_subcalculations':statistics.mean(r['coverage_subcalculations'] for r in rows)})
    for topology in a.topologies:
        for budget in sorted(a.budgets):
            deltas = []
            for seed in range(a.seed_start,a.seed_start+a.runs):
                records = paired[(topology,budget,seed)]
                if set(records) != {'NSGA2','random_search'}:
                    raise AssertionError('Missing matched seed')
                deltas.append(records['NSGA2']-records['random_search'])
            ci = paired_bootstrap(deltas,seed=budget+a.seed_start, reps=a.bootstrap)
            intervals.append({'topology':topology,'budget':budget,
                              'comparison':'NSGA2 minus random_search',**ci})

    write_csv(out/'runs.csv', all_runs)
    write_csv(out/'summary.csv', summary)
    write_csv(out/'paired_bootstrap.csv', intervals)
    write_csv(out/'oracle_front.csv', exact_fronts)
    write_csv(out/'observed_fronts.csv', all_fronts)
    write_csv(out/'greedy_placements.csv', greedy_fronts)
    write_csv(out/'oracle_summary.csv', reference_meta)

    fig, axes = plt.subplots(1, len(a.topologies), figsize=(5.4*len(a.topologies),4.5),squeeze=False)
    for j, name in enumerate(a.topologies):
        ax=axes[0][j]
        for method in ('NSGA2','random_search'):
            items=sorted((r for r in summary if r['topology']==name and r['algorithm']==method),
                         key=lambda r:r['budget'])
            ax.errorbar([i['budget'] for i in items],
                        [100*i['mean_hv_ratio'] for i in items],
                        yerr=[100*i['sd_hv_ratio'] for i in items],
                        marker='o',capsize=4,label=method)
        ax.set(title=name,xlabel='Candidate evaluations (equal budget)',
               ylabel='Exact Pareto hypervolume recovered (%)',ylim=(0,105))
        ax.set_xticks(sorted(a.budgets))
        ax.grid(alpha=.2)
        ax.legend()
    fig.suptitle('E19: multi-objective search performance on simulated network scenarios')
    fig.tight_layout()
    fig.savefig(out/'pareto_hypervolume.png',dpi=165,bbox_inches='tight')
    plt.close(fig)

    fig,axes=plt.subplots(1,len(a.topologies),figsize=(5*len(a.topologies),4.5),squeeze=False)
    for j,topology in enumerate(a.topologies):
        ax=axes[0][j]
        for k in range(1,a.max_sensors+1):
            pts=[p for p in exact_fronts if p['topology']==topology and p['sensor_count']==k]
            ax.scatter([100*p['nominal'] for p in pts],[100*p['worst_failure'] for p in pts],
                       label=f'{k} sensor(s)',s=58)
        ax.set(title=topology,xlabel='Nominal coverage (%)',
               ylabel='Worst one-sensor-failure coverage (%)',xlim=(0,104),ylim=(-3,104))
        ax.legend()
        ax.grid(alpha=.2)
    fig.suptitle('E19: exactly enumerated Pareto trade-offs (unit-cost proxy)')
    fig.tight_layout()
    fig.savefig(out/'exact_pareto_fronts.png',dpi=165,bbox_inches='tight')
    plt.close(fig)

    source_output_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in sorted(out.glob('*.csv'))}
    manifest = {'experiment':'E19: three-objective variable-cost sensor placement',
                'scope':'Historical topology connectivity; simulated paths, weights, security roles; NO measured deployments',
                'objectives':['max nominal weighted attack-path coverage',
                              'max worst single-sensor-failure coverage',
                              'min number of sensors (hypothetical equal unit cost)'],
                'algorithm_note':'Elitist, nondominated-sorting, crowding-distance NSGA-II-style variable-length bit mask with feasible repair; maintains an all-evaluations Pareto archive',
                'reference_note':'Exhaustive enumeration for each topology and each sensor count from 1 through max_sensors; references NOT equal-budget competitors',
                'hypervolume_note':'Exact 3-D normalized dominated volume with 2-D rectangular-union slices per integer sensor-cost level; reference (0 nominal,0 robust,0 cost utility)',
                'fitness_budget_note':'One candidate evaluation computes normal and all k single-sensor-failure coverages; coverage_subcalculations also recorded because candidate cost varies with k',
                'scenario_topologies':reference_meta,'max_sensors':a.max_sensors,
                'paths_per_pair':a.paths_per_pair,'runs_per_group':a.runs,
                'seeds':list(range(a.seed_start,a.seed_start+a.runs)),
                'budgets':sorted(a.budgets),'population_size':a.population_size,
                'bootstrap':a.bootstrap,'stochastic_runs':len(all_runs),
                'stochastic_candidate_evaluations':sum(r['evaluations'] for r in all_runs),
                'stochastic_coverage_subcalculations':sum(r['coverage_subcalculations'] for r in all_runs),
                'exact_candidate_evaluations':sum(x['oracle_evaluations'] for x in reference_meta),
                'outputs_sha256':source_output_hashes,
                'statistical_note':'Paired bootstrap on identical pseudorandom seed identifiers, no multiple-comparison adjustment; an exploratory computational benchmark, not independent real-world replication',
                'physical_validation':False}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(f'E19 complete: {len(all_runs)} stochastic runs, '
          f'{manifest["stochastic_candidate_evaluations"]:,} candidate evaluations, '
          f'{manifest["exact_candidate_evaluations"]:,} exact enumerations.')
    print('Output:',out)
    return manifest


if __name__=='__main__':
    execute()
