"""E10: reproducibility checks for already-produced E07–E09 evidence.

This diagnostic does not run or tune an optimiser and does not write assessed
research conclusions. It checks files, source provenance, pairing, consistency
and numerical summaries, and writes evidence tables for human review.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_INPUTS = {
    'E07': ROOT / 'results/E07_larger_topologies/summary.csv',
    'E08': ROOT / 'results/E08_parameter_sensitivity/summary.csv',
    'E09_RUNS': ROOT / 'results/E09_seed_robustness/runs.csv',
    'E09_SUMMARY': ROOT / 'results/E09_seed_robustness/summary.csv',
    'E09_MANIFEST': ROOT / 'results/E09_seed_robustness/manifest.json',
    'E09_EXACT': ROOT / 'results/E09_seed_robustness/deterministic_references.csv',
    'E09_BOOTSTRAP': ROOT / 'results/E09_seed_robustness/paired_bootstrap.csv',
}
TOLERANCE = 1e-10


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline='', encoding='utf-8-sig') as handle:
        return list(csv.DictReader(handle))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def evaluate(root: Path = ROOT) -> dict:
    # The root argument supports reproducible audit testing on a clean extraction.
    inputs = {k: root / v.relative_to(ROOT) for k, v in BASE_INPUTS.items()}
    checks: list[dict] = []
    comparisons: list[dict] = []
    recomputed: list[dict] = []

    def record(name: str, passed: bool, details: str, *, severity: str = 'error') -> None:
        checks.append({
            'check': name,
            'result': 'PASS' if passed else ('WARN' if severity == 'warning' else 'FAIL'),
            'detail': details,
        })

    for label, path in inputs.items():
        record(f'input_{label}', path.is_file(), str(path.relative_to(root)))
    if any(item['result'] == 'FAIL' for item in checks):
        return {'checks': checks, 'comparisons': comparisons, 'recomputed': recomputed}

    e07 = read_csv(inputs['E07'])
    e08 = read_csv(inputs['E08'])
    runs = read_csv(inputs['E09_RUNS'])
    e09summary = read_csv(inputs['E09_SUMMARY'])
    exact = read_csv(inputs['E09_EXACT'])
    manifest = json.loads(inputs['E09_MANIFEST'].read_text(encoding='utf-8'))
    pairs = read_csv(inputs['E09_BOOTSTRAP'])
    e07_by = {r['topology']: r for r in e07}
    scenario_by = {r['topology']: r for r in manifest['scenarios']}
    summary_by = {(r['topology'],r['method']): r for r in e09summary}

    record('all_topologies_present', set(e07_by) == set(scenario_by) == {r['topology'] for r in runs},
           f"E07={sorted(e07_by)}; E09={sorted(scenario_by)}")

    # E08 baseline should exactly reproduce E07 (same discovery seeds).
    reference_count = 0
    ref_mismatches = []
    for r in e08:
        if str(r['is_reference']) != '1':
            continue
        reference_count += 1
        key = r['algorithm'] + '_mean'
        if r['topology'] not in e07_by or key not in e07_by[r['topology']]:
            ref_mismatches.append(f"{r['topology']} {r['group']} {r['algorithm']}: missing E07 comparator")
            continue
        expected = float(e07_by[r['topology']][key])
        actual = float(r['mean_coverage'])
        comparisons.append({'network':r['topology'], 'source':'E07_vs_E08',
                            'method':r['algorithm'], 'mean_reference':expected,
                            'mean_check':actual,'absolute_difference':abs(expected-actual),
                            'remark':r['group']+' reference configuration'})
        if abs(expected-actual)>TOLERANCE:
            ref_mismatches.append(f"{r['topology']} {r['group']} {r['algorithm']}: {expected} vs {actual}")
    record('E08_reference_matches_E07', reference_count > 0 and not ref_mismatches,
           f'{reference_count} repeated reference rows; differences={ref_mismatches}')

    expected_seeds = set(int(n) for n in manifest['confirmation_seeds'])
    discovery = set(range(int(manifest['discovery_seed_range'][0]),
                          int(manifest['discovery_seed_range'][1])+1))
    actual_seeds = {int(r['seed']) for r in runs}
    record('E09_seeds_not_used_in_discovery', not (actual_seeds & discovery),
           f'{len(actual_seeds)} unique confirmation seeds; {len(actual_seeds & discovery)} overlap')
    record('E09_seeds_match_manifest', actual_seeds == expected_seeds,
           f'manifest: {len(expected_seeds)} seeds; raw E09: {len(actual_seeds)} seeds')

    grouped: dict[tuple[str,str], list[dict[str,str]]] = defaultdict(list)
    for row in runs:
        grouped[(row['topology'], row['method'])].append(row)
    record('E09_run_counts_match_summary', len(runs) == sum(int(x['runs']) for x in e09summary)
           and all(len(grouped.get(key,[])) == int(s['runs']) for key,s in summary_by.items())
           and set(grouped) == set(summary_by),
           f"{len(runs)} raw rows; {len(grouped)} network/method groups; "
           f"{sum(int(x['runs']) for x in e09summary)} declared rows")
    record('E09_budget_match', all(int(r['evaluations']) == int(manifest['parameters']['evaluations']) for r in runs),
           f"{manifest['parameters']['evaluations']} recorded evaluations per stochastic run")
    record('E09_total_fitness_calls', sum(int(r['evaluations']) for r in runs)
           == manifest['fitness_calls_stochastic'],
           f"raw={sum(int(r['evaluations']) for r in runs)}; manifest={manifest['fitness_calls_stochastic']}")
    record('E09_sensor_failure_monotonicity', all(
            0 <= float(r['worst_failure_coverage']) <= float(r['mean_failure_coverage']) + TOLERANCE
            <= float(r['coverage']) + TOLERANCE <= 1 + 2*TOLERANCE for r in runs),
           'Failure coverage must not exceed normal coverage under the fixed path-union model')

    summary_failures=[]
    for key, rows in sorted(grouped.items()):
        s=summary_by.get(key)
        if s is None:
            continue
        for column, summary_column, sd_column in [
                ('coverage','mean_coverage','sd_coverage'),
                ('worst_failure_coverage','mean_worst_failure','sd_worst_failure')]:
            vals=[float(x[column]) for x in rows]
            mean = statistics.mean(vals)
            sd=statistics.stdev(vals) if len(vals)>1 else 0.
            recomputed.append({'network':key[0], 'method':key[1], 'metric':column,
                               'n':len(vals), 'mean_recomputed':mean,
                               'mean_reported':float(s[summary_column]),
                               'sd_recomputed':sd, 'sd_reported':float(s[sd_column])})
            if abs(mean-float(s[summary_column]))>TOLERANCE or abs(sd-float(s[sd_column]))>TOLERANCE:
                summary_failures.append(f'{key}/{column}')
    record('E09_summary_recomputes_from_raw_rows', not summary_failures,
           f'{len(recomputed)} aggregate metrics rechecked; mismatches={summary_failures}')

    oracle_problems=[]
    for network, scene in scenario_by.items():
        rs=[r for r in exact if r['topology']==network]
        greedy=next((r for r in rs if r['method']=='greedy'),None)
        optimum=next((r for r in rs if r['method']=='exact_nominal'),None)
        robust=next((r for r in rs if r['method']=='exact_robustness'),None)
        if not (greedy and optimum and robust):
            oracle_problems.append(network+' missing deterministic comparator')
            continue
        for r in runs:
            if r['topology'] != network:
                continue
            if float(r['coverage'])>float(optimum['coverage'])+TOLERANCE:
                oracle_problems.append(network+' stochastic score exceeds exact nominal optimum')
                break
            if float(r['worst_failure_coverage'])>float(robust['worst_failure_coverage'])+TOLERANCE:
                oracle_problems.append(network+' stochastic failure score exceeds exact robust optimum')
                break
        if abs(float(greedy['coverage'])-float(optimum['coverage']))>TOLERANCE:
            oracle_problems.append(network+' greedy differs from exact nominal optimum')
        if abs(float(optimum['coverage'])-float(scene['original_objective_exact']['weighted_coverage']))>TOLERANCE:
            oracle_problems.append(network+' E09 manifest nominal optimum mismatch')
    record('exact_references_bound_stochastic_results', not oracle_problems,
           'Greedy, exact and observed stochastic runs crosschecked; problems='+str(oracle_problems))
    record('bootstrap_paired_results_present', len(pairs)>0 and all(int(r['runs'])==30 for r in pairs),
           f'{len(pairs)} exploratory paired comparisons; not multiplicity-corrected')
    pair_errors=[]
    for item in pairs:
        try:
            a,b=item['comparison'].split(' minus ',1)
            network=item['topology']
            field=item['metric']
            a_values={int(r['seed']):float(r[field]) for r in grouped[(network,a)]}
            b_values={int(r['seed']):float(r[field]) for r in grouped[(network,b)]}
            if a_values.keys()!=b_values.keys() or not a_values:
                pair_errors.append(network+' '+item['comparison']+' seed mismatch')
                continue
            delta=[100*(a_values[k]-b_values[k]) for k in sorted(a_values)]
            actual=statistics.mean(delta)
            lo,hi=float(item['bootstrap_95_low_pp']),float(item['bootstrap_95_high_pp'])
            if (abs(actual-float(item['mean_delta_pp']))>TOLERANCE
                or int(item['positive_seed_deltas'])!=sum(d>1e-12 for d in delta)
                or int(item['zero_seed_deltas'])!=sum(abs(d)<=1e-12 for d in delta)
                or lo>hi):
                pair_errors.append(network+' '+item['comparison']+' '+field+' mismatch')
        except (KeyError,ValueError) as ex:
            pair_errors.append(str(ex))
    record('E09_paired_effect_means_recompute', not pair_errors,
           f'{len(pairs)} paired comparisons rechecked; mismatches={pair_errors}')

    for network, scene in scenario_by.items():
        # Confirm these are actual sourced topology files, not synthetic network connectivity.
        path = root/'data'/'topologies'/f'{network}_derived.json'
        record('topology_file_'+network, path.is_file() and sha256(path)==scene['dataset_sha256'],
               f"{network}: SHA-256 of archived derived topology; {path.name}")
        record('exact_oracle_available_'+network, int(scene['placement_count']) <= 2000,
               f"{scene['placement_count']} feasible placements; exhaustive reference obtainable")

    # These warnings are explanatory scope limits, not failed computations.
    record('CAUTION_independent_seeds_not_independent_networks', False,
           'E09 seeds are unseen, but all network topology and attack-path assumptions are reused',severity='warning')
    record('CAUTION_simulated_coverage_not_IDS_accuracy', False,
           'Objective measures weighted path intersection, not actual cyber intrusion detection',severity='warning')
    record('CAUTION_E08_multiple_parameter_comparisons', False,
           'Exploratory parameter comparisons require cautious interpretation; E09 is limited confirmation',severity='warning')
    record('CAUTION_exact_search_tractable', False,
           'All three larger instances still contain <=1,485 feasible placements; greedy achieved nominal optimum',severity='warning')
    return {'checks':checks,'comparisons':comparisons,'recomputed':recomputed,
            'inputs':{k:{'path':str(v.relative_to(root)),'sha256':sha256(v)} for k,v in inputs.items()},
            'networks':len(scenario_by),'e09_runs':len(runs), 'e09_seeds':len(actual_seeds)}


def main(argv: list[str] | None = None) -> int:
    p=argparse.ArgumentParser(description='E10 reproducibility/evidence audit (no optimisation rerun)')
    p.add_argument('--output-root', type=Path, default=ROOT/'results'/'E10_evidence_audit')
    args=p.parse_args(argv)
    out=args.output_root
    out.mkdir(parents=True,exist_ok=True)
    report=evaluate()
    write_csv(out/'validation_checks.csv',report['checks'],['check','result','detail'])
    write_csv(out/'cross_stage_reference_checks.csv',report['comparisons'],
              ['network','source','method','mean_reference','mean_check','absolute_difference','remark'])
    write_csv(out/'e09_aggregates_recomputed.csv',report['recomputed'],
              ['network','method','metric','n','mean_recomputed','mean_reported','sd_recomputed','sd_reported'])
    (out/'audit_manifest.json').write_text(json.dumps({k:v for k,v in report.items()
        if k not in {'checks','comparisons','recomputed'}},indent=2),encoding='utf-8')
    counts=Counter(c['result'] for c in report['checks'])
    print('E10 evidence audit: ',dict(counts))
    print('Input E09 stochastic runs:',report.get('e09_runs','n/a'))
    print('Results:',out)
    return 1 if counts['FAIL'] else 0


if __name__=='__main__':
    sys.exit(main())
