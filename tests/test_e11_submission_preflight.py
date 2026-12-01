from __future__ import annotations
import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location('e11_preflight', ROOT/'scripts/run_e11_submission_preflight.py')
assert SPEC and SPEC.loader
MODULE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_e11_default_reports_assessed_items_pending():
    items=MODULE.evaluate(ROOT)
    keyed={x['check']:x for x in items}
    assert keyed['Student report PDF']['status']=='PENDING'
    assert keyed['Student video']['status']=='PENDING'
    assert keyed['Weekly Moodle wiki']['status']=='PENDING'


def test_e11_archive_evidence_present():
    items=MODULE.evaluate(ROOT)
    assert not [x for x in items if x['status']=='FAIL']
    assert next(x for x in items if x['check']=='Three E07 topologies')['status']=='PASS'
    assert next(x for x in items if x['check']=='E09 unused confirmation seeds')['status']=='PASS'


def test_e11_missing_pdf_is_failure(tmp_path):
    keyed={x['check']:x for x in MODULE.evaluate(ROOT,report_pdf=tmp_path/'absent.pdf')}
    assert keyed['Student report PDF']['status']=='FAIL'


def test_e11_empty_pdf_not_claimed_complete(tmp_path):
    path=tmp_path/'invalid.pdf'
    path.write_text('not a PDF',encoding='utf-8')
    status=[x['status'] for x in MODULE.evaluate(ROOT, report_pdf=path) if x['check']=='Student report PDF']
    assert status == ['FAIL']


def test_code_archive_does_not_require_separate_assessed_deliverables():
    # Report, wiki and video are submitted separately from the code/evidence ZIP.
    checked_paths=set(MODULE.REQUIRED.values())
    assert not any(p.startswith(('report/', 'wiki/', 'video/')) for p in checked_paths)
    assert 'docs/E11_Final_Report_Worksheet.md' not in checked_paths


def test_optional_assessed_items_remain_pending_when_not_supplied():
    keyed={x['check']:x['status'] for x in MODULE.evaluate(ROOT)}
    assert keyed['Student report PDF']=='PENDING'
    assert keyed['Student video']=='PENDING'
    assert keyed['Weekly Moodle wiki']=='PENDING'
