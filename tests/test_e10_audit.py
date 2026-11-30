"""E10 checks on the archived experimental evidence, with no new optimisation runs."""
from pathlib import Path
import importlib.util

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location('run_e10_evidence_audit',ROOT/'scripts/run_e10_evidence_audit.py')
assert SPEC and SPEC.loader
MODULE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_e10_archive_input_files_present():
    assert all(path.is_file() for path in MODULE.BASE_INPUTS.values())


def test_e10_reference_and_summary_consistency():
    report=MODULE.evaluate()
    assert not [x for x in report['checks'] if x['result']=='FAIL']
    assert report['e09_runs']==390
    assert report['e09_seeds']==30
    assert len(report['comparisons'])==21
    assert len(report['recomputed'])==26


def test_e10_runs_do_not_improve_after_sensor_failure():
    audit=MODULE.evaluate()
    matching={c['check']:c['result'] for c in audit['checks']}
    assert matching['E09_sensor_failure_monotonicity']=='PASS'
    assert matching['E09_seeds_not_used_in_discovery']=='PASS'
