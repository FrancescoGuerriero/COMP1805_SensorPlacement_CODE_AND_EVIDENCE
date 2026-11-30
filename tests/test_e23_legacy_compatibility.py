"""Retain older E23 test compatibility without weakening canonical recomputation."""
import csv,json,sys
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_e23_evidence_check import audit

def test_legacy_e23_keyword_and_budget_integrity(tmp_path):
    meta={'training_scenarios':8,'holdout_scenarios':6,'run_count':3}
    (tmp_path/'manifest.json').write_text(json.dumps(meta))
    with (tmp_path/'runs.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,['topology','method','seed','candidate_fitness_calls','optimisation_scenario_calls'])
        w.writeheader()
        w.writerows([{'topology':'Aarnet','method':'GA_robust','seed':1,'candidate_fitness_calls':20,'optimisation_scenario_calls':160},
                     {'topology':'Aarnet','method':'GA_nominal','seed':1,'candidate_fitness_calls':20,'optimisation_scenario_calls':20},
                     {'topology':'Aarnet','method':'GA_costmatched','seed':1,'candidate_fitness_calls':160,'optimisation_scenario_calls':160}])
    result=audit(output_root=tmp_path)
    assert result['status']=='PASS' and result['runs']==3
    assert 'legacy' in result['audit_scope']
    s=(tmp_path/'runs.csv').read_text().replace('20,160','20,150')
    (tmp_path/'runs.csv').write_text(s)
    with pytest.raises(AssertionError):audit(output_root=tmp_path)
