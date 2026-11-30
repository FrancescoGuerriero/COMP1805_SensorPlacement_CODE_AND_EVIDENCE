#!/usr/bin/env python3
"""Audit user-run E13 evidence, then decompose missed attacks: routing vs IDS.

Run after E13 on Windows; does not rerun the dataset or tune the classifier.
"""
from __future__ import annotations
import argparse
import csv
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from sensorplacement.overlay_validation import check_e13
from sensorplacement.e13_diagnostics import analyze_summary_row


def run(root:Path, output:Path) -> list[dict]:
    status,explanation=check_e13(root)
    print(f'E13 evidence verification: {status} — {explanation}')
    if status!='PASS':
        raise RuntimeError('E13 evidence must pass verification before producing a diagnostic; run E13 and check its original CSV files')
    source=root/'results/E13_overlay_validation/summary.csv'
    with source.open(newline='',encoding='utf8') as f:
        result=[analyze_summary_row(r) for r in csv.DictReader(f)]
    if (len(result)!=12 or {r['topology'] for r in result}!={'Aarnet','Geant2012','Garr201201'} or
        {r['method'] for r in result}!={'GA_reference','BPSO_reference','random_search','greedy'} or
        len({(r['topology'],r['method']) for r in result})!=12):
        raise ValueError('Expected exactly four placement comparisons for each of three topologies')
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
    print(f'{"Network":<12} {"Placement":<16} {"Observed":>9} {"TP":>3} {"FN route":>9} {"FN IDS":>7} {"Recall":>8} {"Prec.":>7} {"F1":>7} {"FPR":>7}')
    for r in result:
        print(f'{r["topology"]:<12} {r["method"]:<16} '
              f'{r["visible_flow_count"]:>3}/{r["flow_count"]:<5} '
              f'{r["true_positives"]:>3} '
              f'{r["missed_no_sensor_observation"]:>9} '
              f'{r["missed_observed_but_not_alerted"]:>7} '
              f'{r["end_to_end_attack_recall"]:>7.1%} '
              f'{r["precision"]:>7.1%} {r["f1"]:>7.1%} '
              f'{r["false_positive_rate"]:>7.1%}')
    if any(r['interpretation']=='VERY_LOW_RECALL' for r in result):
        print('CAUTION: IDS attack recall <=5% in at least one run. Do not claim effective attack detection.')
    print('Scope: Observations are from a localhost TCP overlay transmitting CIC-IDS2017 feature records; NO field network validation.')
    print('Diagnostic:',output)
    return result


def main(argv=None)->int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root',type=Path,default=ROOT)
    parser.add_argument('--output',type=Path,default=None)
    a=parser.parse_args(argv)
    out=a.output or a.project_root/'results/E13_interpretation/diagnostic_summary.csv'
    try:
        run(a.project_root,out)
    except (RuntimeError,ValueError,OSError) as exc:
        print('E13 diagnosis cannot proceed:',exc,file=sys.stderr)
        return 2
    return 0
if __name__=='__main__':
    raise SystemExit(main())
