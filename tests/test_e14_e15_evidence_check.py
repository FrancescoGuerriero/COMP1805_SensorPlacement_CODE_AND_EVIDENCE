"""E14/E15 verifier fixture tests."""
from __future__ import annotations
import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
S=importlib.util.spec_from_file_location('e1415_audit',ROOT/'scripts/run_e14_e15_evidence_check.py')
assert S and S.loader
m=importlib.util.module_from_spec(S);S.loader.exec_module(m)


def test_absent_genuine_e14_data_is_pending(tmp_path):
    status,_=m.check_e14(tmp_path)
    assert status=='PENDING'


def test_absent_e15_result_is_pending(tmp_path):
    status,_=m.check_e15(tmp_path)
    assert status=='PENDING'


def test_real_e15_archive_records_are_consistent():
    status,explanation=m.check_e15(ROOT)
    assert status=='PASS',explanation
    assert 'runs' in explanation and 'optimisation evaluations' in explanation
