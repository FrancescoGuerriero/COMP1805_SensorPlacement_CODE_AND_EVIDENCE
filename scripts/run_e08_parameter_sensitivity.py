"""E08: controlled one-factor-at-a-time GA/BPSO parameter sensitivity.

Keeps the E07 topology, simulated paths, coverage objective, seed schedule,
and exact objective-call budget unchanged. Reference settings are *shared*
across sweeps, not counted as extra independent experiments.

This is exploratory parameter tuning, not a held-out generalisation test.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))

from sensorplacement.bpso import BPSOConfig, binary_pso  # noqa: E402
from sensorplacement.ga import GAConfig, genetic_algorithm  # noqa: E402
from sensorplacement.baselines import exhaustive_optimum, greedy_placement  # noqa: E402
from sensorplacement.scenario import build_scenario  # noqa: E402
from sensorplacement.topology import load_topology, lookup_nodes  # noqa: E402
from run_e07_larger_topologies import SCENARIOS, summarise, write_csv  # noqa: E402


@dataclass(frozen=True)
class Setting:
    group: str
    parameter: str
    algorithm: str
    value: float
    label: str
    reference: bool
    config_id: str
    config: BPSOConfig | GAConfig


def make_settings(eligible_count: int, evaluations: int = 100, size: int = 20) -> list[Setting]:
    """Build 21 group entries with shared algorithm reference configurations.

    E08-F has three levels for each of GA and BPSO. BPSO reference appears
    in A/B/C/F, and GA reference in D/E/F; same RNG seed and configuration
    always resolves to the same config_id and is run exactly once per seed.
    """
    if eligible_count < 4 or evaluations < 40:
        raise ValueError('Requires >=4 eligible nodes and evaluation budget >=40')
    if size != 20:
        raise ValueError('E08 reference size fixed at 20 for the documented matrix')
    base_bpso = BPSOConfig(swarm_size=20, evaluation_budget=evaluations)
    base_ga = GAConfig(population_size=20, evaluation_budget=evaluations,
                       mutation_rate=1.0 / eligible_count)
    settings: list[Setting] = []
    # Identical configurations have identical signatures, including a
    # reference reused in another OFAT experiment.
    aliases: dict[tuple, str] = {}

    def add(group: str, parameter: str, algo: str, label: str, value: float,
            cfg: BPSOConfig | GAConfig, reference: bool) -> None:
        cfg.validate()
        signature = (algo, tuple(sorted(asdict(cfg).items())))
        if signature not in aliases:
            aliases[signature] = (
                f'{algo}_reference' if reference
                else f'{algo}_{group}_{label.replace("/", "_").replace(".", "p")}'
            )
        settings.append(Setting(group, parameter, algo, value, label,
                                reference, aliases[signature], cfg))

    for v in (0.4, 0.7, 0.9):
        add('E08-A', 'inertia', 'BPSO', str(v), v,
            BPSOConfig(swarm_size=20, evaluation_budget=evaluations,
                       inertia=v), v == 0.7)
    for v in (1.0, 1.5, 2.0):
        add('E08-B', 'cognitive', 'BPSO', str(v), v,
            BPSOConfig(swarm_size=20, evaluation_budget=evaluations,
                       cognitive=v), v == 1.5)
    for v in (1.0, 1.5, 2.0):
        add('E08-C', 'social', 'BPSO', str(v), v,
            BPSOConfig(swarm_size=20, evaluation_budget=evaluations,
                       social=v), v == 1.5)
    for mult in (0.5, 1.0, 2.0):
        add('E08-D', 'mutation_multiplier', 'GA', f'{mult:g}/m', mult,
            GAConfig(population_size=20, evaluation_budget=evaluations,
                     mutation_rate=mult / eligible_count), mult == 1.0)
    for v in (0.6, 0.8, 0.95):
        add('E08-E', 'crossover', 'GA', str(v), v,
            GAConfig(population_size=20, evaluation_budget=evaluations,
                     crossover_rate=v, mutation_rate=1.0/eligible_count), v == 0.8)
    for algo in ('BPSO', 'GA'):
        for n in (10, 20, 40):
            if algo == 'BPSO':
                cfg = BPSOConfig(swarm_size=n, evaluation_budget=evaluations)
            else:
                cfg = GAConfig(population_size=n, evaluation_budget=evaluations,
                               mutation_rate=1.0/eligible_count)
            add('E08-F', 'population_size', algo, str(n), float(n), cfg, n == 20)

    assert len(settings) == 21
    # Exactly two reference configurations are shared across all groups.
    assert len({s.config_id for s in settings if s.reference}) == 2
    return settings


def _mean_delta_by_seed(rows: list[dict], control_rows: list[dict]) -> dict:
    base = {r['seed']: r['coverage'] for r in control_rows}
    actual = {r['seed']: r['coverage'] for r in rows}
    if base.keys() != actual.keys():
        raise ValueError('Cannot compare runs with different seed schedules')
    diffs = [100.0 * (actual[seed] - base[seed]) for seed in sorted(base)]
    sd = statistics.stdev(diffs) if len(diffs) > 1 else 0.0
    mean = statistics.mean(diffs)
    return {
        'mean_delta_pp_vs_reference': mean,
        'paired_delta_sd_pp': sd,
        'exploratory_95pct_ci_lower_pp': mean - 1.96 * sd / math.sqrt(len(diffs)),
        'exploratory_95pct_ci_upper_pp': mean + 1.96 * sd / math.sqrt(len(diffs)),
    }


def _plot_group(group: str, rows: list[dict], filename: Path) -> None:
    chosen = [r for r in rows if r['group'] == group]
    if not chosen:
        return
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    algos = sorted({r['algorithm'] for r in chosen})
    topologies = sorted({r['topology'] for r in chosen})
    for algo in algos:
        for topology in topologies:
            group_rows = sorted(
                [r for r in chosen if r['algorithm'] == algo and r['topology'] == topology],
                key=lambda x: x['parameter_value'])
            if not group_rows:
                continue
            ax.errorbar([r['parameter_value'] for r in group_rows],
                        [100*r['mean_coverage'] for r in group_rows],
                        yerr=[100*r['sample_sd_coverage'] for r in group_rows],
                        marker='o', capsize=3, label=f'{algo} · {topology}')
    description = {
        'E08-A': 'BPSO inertia', 'E08-B': 'BPSO cognitive coefficient',
        'E08-C': 'BPSO social coefficient', 'E08-D': 'GA mutation multiplier',
        'E08-E': 'GA crossover probability', 'E08-F': 'Population / swarm size',
    }[group]
    ax.set(title=f'{group}: {description}',
           xlabel=description + (' (× 1/m)' if group == 'E08-D' else ''),
           ylabel='Mean best weighted coverage (%)')
    ax.set_ylim(0,101)
    ax.grid(alpha=.2)
    ax.legend(fontsize=8, ncol=2)
    fig.text(.02, .01, 'Bars: sample SD over independent seeds. Real topology, hypothetical attack paths and weights.', fontsize=8)
    fig.tight_layout(rect=(0,.045,1,1))
    fig.savefig(filename, dpi=150)
    plt.close(fig)


def _plot_relative(summary: list[dict], output: Path) -> None:
    fig, ax = plt.subplots(figsize=(11,6))
    display = [r for r in summary if not r['is_reference']]
    # Descriptive differences to each algorithm's shared baseline on the same seeds.
    x = list(range(len(display)))
    y = [r['mean_delta_pp_vs_reference'] for r in display]
    colors = ['#1f77b4' if r['algorithm']=='BPSO' else '#ff7f0e' for r in display]
    ax.bar(x, y, color=colors)
    ax.set_xticks(x, [f"{r['topology']}\n{r['group']} {r['parameter_label']}"
                       for r in display], rotation=90, fontsize=7)
    ax.axhline(0, color='black', linewidth=.8)
    ax.set(ylabel='Mean paired coverage difference vs default (percentage points)',
           title='E08: exploratory one-factor parameter changes vs unchanged reference')
    ax.grid(axis='y', alpha=.18)
    fig.tight_layout()
    fig.savefig(output, dpi=135)
    plt.close(fig)


def _verify_e07_reference(root: Path, runs: list[dict], seed: int, n_runs: int,
                          evaluations: int, path_cap: int) -> dict:
    """Compare raw results with E07, only when the exact setup matches."""
    prev = root/'results'/'E07_larger_topologies'/'runs_all.csv'
    eligible = seed == 1805 and n_runs == 30 and evaluations == 100 and path_cap == 8
    if not eligible or not prev.exists():
        return {'performed': False, 'reason': 'non-matching experimental setup or missing E07 results'}
    with prev.open(encoding='utf-8', newline='') as fh:
        old = {(r['topology'], r['seed'], r['algorithm']): float(r['coverage'])
               for r in csv.DictReader(fh)}
    checked = 0
    for r in runs:
        if r['config_id'] not in ('GA_reference','BPSO_reference'):
            continue
        key = (r['topology'],str(r['seed']),r['algorithm'])
        if key not in old:
            raise ValueError(f'E07 lacks reference record: {key}')
        if not math.isclose(r['coverage'],old[key],abs_tol=1e-12,rel_tol=0):
            raise AssertionError(f'Reference mismatch against E07: {key}')
        checked += 1
    return {'performed': True, 'checked_reference_runs': checked, 'matches': True}


def run(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(description='E08 OFAT sensitivity on fixed E07 topology scenarios')
    parser.add_argument('--runs', type=int, default=30)
    parser.add_argument('--evaluations', type=int, default=100)
    parser.add_argument('--seed', type=int, default=1805)
    parser.add_argument('--max-paths-per-pair', type=int, default=8)
    parser.add_argument('--topologies', nargs='+', choices=list(SCENARIOS), default=list(SCENARIOS))
    parser.add_argument('--output-root', type=Path, default=ROOT/'results'/'E08_parameter_sensitivity')
    args = parser.parse_args(argv)
    if args.runs < 2: raise ValueError('At least two runs needed for sample statistics')
    if args.evaluations < 40: raise ValueError('Must cover initial population size 40')
    if args.max_paths_per_pair < 1: raise ValueError('Path cap must be >=1')
    args.output_root.mkdir(parents=True, exist_ok=True)

    raw_runs: list[dict] = []
    raw_hist: list[dict] = []
    summary: list[dict] = []
    scenario_info: list[dict] = []
    aliases: list[dict] = []
    seeds = list(range(args.seed, args.seed+args.runs))

    for topology in args.topologies:
        spec = SCENARIOS[topology]
        input_path = ROOT/'data'/'topologies'/f'{topology}_derived.json'
        graph, metadata = load_topology(input_path)
        scenario = build_scenario(graph, lookup_nodes(graph,spec['entries']),
                                  lookup_nodes(graph,spec['targets']),spec['k'],args.max_paths_per_pair)
        oracle = exhaustive_optimum(scenario, max_combinations=2000)
        greedy, _ = greedy_placement(scenario)
        settings = make_settings(len(scenario.eligible),args.evaluations)
        unique = {s.config_id: s for s in settings}
        if len(unique) >= len(settings):
            raise AssertionError('Reference configurations should be shared')
        scenario_info.append({
            'topology':topology, 'nodes':graph.number_of_nodes(),
            'edges':graph.number_of_edges(), 'eligible':len(scenario.eligible),
            'sensor_budget':scenario.sensor_budget, 'paths':len(scenario.paths),
            'feasible_placements':math.comb(len(scenario.eligible),scenario.sensor_budget),
            'dataset_sha256':hashlib.sha256(input_path.read_bytes()).hexdigest(),
            'source': metadata, 'path_rule':scenario.path_selection_rule,
            'weight_rule':scenario.weight_rule,
            'exact_optimum':oracle.weighted_coverage,
            'greedy_coverage':greedy.weighted_coverage,
        })
        for setting in settings:
            aliases.append({
                'topology':topology,'group':setting.group,'parameter':setting.parameter,
                'algorithm':setting.algorithm, 'parameter_label':setting.label,
                'parameter_value':setting.value, 'is_reference':int(setting.reference),
                'config_id':setting.config_id,'config_json':json.dumps(asdict(setting.config),sort_keys=True)
            })
        # Each unique config/seed pair executes once; reference results shared
        # across groups and not treated as additional independent repetitions.
        output_for_config: dict[str,list[dict]] = {}
        for setting in unique.values():
            rows = []
            for seed in seeds:
                started = perf_counter()
                if setting.algorithm == 'GA':
                    record = genetic_algorithm(scenario,seed=seed,config=setting.config)
                else:
                    record = binary_pso(scenario,seed=seed,config=setting.config)
                elapsed = perf_counter()-started
                result = record.result
                assert result.evaluations==args.evaluations
                assert len(result.sensors)==spec['k']
                row = {
                    'topology':topology, 'algorithm':setting.algorithm,
                    'config_id':setting.config_id, 'seed':seed,
                    'coverage':result.weighted_coverage,
                    'coverage_percent':100*result.weighted_coverage,
                    'gap_to_exact_pp':100*(oracle.weighted_coverage-result.weighted_coverage),
                    'exact_hit':int(abs(result.weighted_coverage-oracle.weighted_coverage)<1e-12),
                    'evaluations':result.evaluations,'runtime_seconds':elapsed,
                    'sensors':';'.join(result.sensors)
                }
                rows.append(row)
                raw_runs.append(row)
                for event in record.history:
                    raw_hist.append({
                        'topology':topology,'algorithm':setting.algorithm,
                        'config_id':setting.config_id,'seed':seed,
                        'evaluation':event['evaluation'],
                        'best_coverage':event['best_coverage'],
                    })
            output_for_config[setting.config_id]=rows
        for setting in settings:
            rows=output_for_config[setting.config_id]
            ctrl=output_for_config[f'{setting.algorithm}_reference']
            stats=summarise([r['coverage'] for r in rows])
            delta=_mean_delta_by_seed(rows, ctrl)
            summary.append({
                'topology':topology,'group':setting.group,
                'algorithm':setting.algorithm,'parameter':setting.parameter,
                'parameter_value':setting.value,'parameter_label':setting.label,
                'is_reference':int(setting.reference),
                'config_id':setting.config_id,'runs':args.runs,
                'evaluation_budget':args.evaluations,
                'mean_coverage':stats['mean'],
                'sample_sd_coverage':stats['sample_sd'],
                'median_coverage':stats['median'],
                'min_coverage':stats['min'],'max_coverage':stats['max'],
                'exact_hit_count':sum(r['exact_hit'] for r in rows),
                'mean_runtime_seconds':statistics.mean(r['runtime_seconds'] for r in rows),
                **delta,
            })
        print(f'{topology}: {graph.number_of_nodes()} nodes, {len(scenario.eligible)} eligible, '
              f'{len(scenario.paths)} simulated paths, budget k={spec["k"]}; '
              f'{len(unique)} unique parameter configurations, {args.runs} runs/config')

    raw_columns=['topology','algorithm','config_id','seed','coverage',
                 'coverage_percent','gap_to_exact_pp','exact_hit',
                 'evaluations','runtime_seconds','sensors']
    hist_columns=['topology','algorithm','config_id','seed','evaluation','best_coverage']
    summary_columns=['topology','group','algorithm','parameter','parameter_value',
                     'parameter_label','is_reference','config_id','runs','evaluation_budget',
                     'mean_coverage','sample_sd_coverage','median_coverage','min_coverage',
                     'max_coverage','exact_hit_count','mean_runtime_seconds',
                     'mean_delta_pp_vs_reference','paired_delta_sd_pp',
                     'exploratory_95pct_ci_lower_pp','exploratory_95pct_ci_upper_pp']
    alias_columns=['topology','group','parameter','algorithm','parameter_label',
                   'parameter_value','is_reference','config_id','config_json']
    write_csv(args.output_root/'runs.csv',raw_runs,raw_columns)
    write_csv(args.output_root/'convergence.csv',raw_hist,hist_columns)
    write_csv(args.output_root/'summary.csv',summary,summary_columns)
    write_csv(args.output_root/'parameter_matrix.csv',aliases,alias_columns)
    # A convenient descriptive lookup; these are exploratory within-sample
    # winners, not externally validated optimal parameter settings.
    top_levels = []
    for topology in args.topologies:
        for group in ('E08-A','E08-B','E08-C','E08-D','E08-E','E08-F'):
            algorithms = ('BPSO','GA') if group=='E08-F' else (('BPSO',) if group in ('E08-A','E08-B','E08-C') else ('GA',))
            for algorithm in algorithms:
                options = [r for r in summary if r['topology']==topology
                           and r['group']==group and r['algorithm']==algorithm]
                winner = max(options, key=lambda r:(r['mean_coverage'], -r['sample_sd_coverage']))
                top_levels.append({k:winner[k] for k in (
                    'topology','group','algorithm','parameter','parameter_label',
                    'mean_coverage','sample_sd_coverage','mean_delta_pp_vs_reference',
                    'exact_hit_count')})
    write_csv(args.output_root/'exploratory_best_levels.csv',top_levels,
              list(top_levels[0]))
    for group in ('E08-A','E08-B','E08-C','E08-D','E08-E','E08-F'):
        _plot_group(group,summary,args.output_root/f'{group}_sensitivity.png')
    _plot_relative(summary,args.output_root/'relative_changes.png')
    cross_check=_verify_e07_reference(ROOT, raw_runs, args.seed,args.runs,
                                       args.evaluations,args.max_paths_per_pair)
    manifest={
        'experiment':'E08 one-factor-at-a-time parameter sensitivity',
        'parameters':vars(args)|{'output_root':str(args.output_root)},
        'seed_schedule':seeds, 'topologies':scenario_info,
        'total_unique_runs':len(raw_runs),
        'total_fitness_calls':sum(r['evaluations'] for r in raw_runs),
        'shared_reference_note':'Reference configs are executed once per topology/seed and reused in each parameter-group summary; do not count reused baselines as extra independent samples.',
        'evaluation_definition':'One actual weighted-coverage call including initial population and repeated candidate placements; GA elites reuse cached fitness.',
        'comparison_design':'One factor at a time (OFAT) with fixed 100 evaluations and 30 seeds; no interaction analysis and no inferential superiority claim.',
        'e07_reference_cross_check':cross_check,
        'caveats':[
            'Real historical network connections, hypothetical entry and target roles and simulated weighted attack paths.',
            'The sensor-count budget is fixed, not a monetary deployment cost.',
            'Independent seeds are paired by index for exploratory differences, not identical stochastic trajectories.',
            'The same networks and seeds are used for parameter exploration: best settings require independent hold-out confirmation before any generalisation claim.',
            'Repeated candidates count toward the objective-evaluation budget; unreported internal overhead may differ.',
            'GA and BPSO have different repair mechanisms; observed differences are not solely caused by nominal parameter values.',
            'Exploratory normal-approximation confidence intervals do not correct for multiple comparisons.',
            'The chosen path weights and k can make the objective saturate; interpret algorithm comparisons with a strong greedy/exact baseline.',
        ]
    }
    (args.output_root/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(f'E08 completed: {len(raw_runs)} independent configuration/seed runs; '
          f'{manifest["total_fitness_calls"]:,} coverage evaluations; '
          f'E07 baseline agreement: {cross_check.get("matches", "not checked")}')
    print(f'Results: {args.output_root}')
    return {'manifest':manifest,'summary':summary,'runs':raw_runs}


if __name__=='__main__':
    run()
