from __future__ import annotations
import csv,sys
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_e22_predeployment_risk import execute
from run_e22_evidence_check import audit


def test_integrity_and_tamper_detection(tmp_path):
    out=execute(['--topologies','Aarnet','--runs','2','--evaluations','20',
                 '--population-size','10','--bootstrap','100','--output-root',str(tmp_path)])
    check=audit(out=out)
    assert check['status']=='PASS' and check['stochastic_runs']==14
    with (out/'runs.csv').open('a') as f:f.write('CORRUPTED\n')
    with pytest.raises(AssertionError,match='Altered E22 evidence'):
        audit(out=out)
