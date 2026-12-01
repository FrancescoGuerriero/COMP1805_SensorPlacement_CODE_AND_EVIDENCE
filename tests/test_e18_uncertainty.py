"""E18: check paired inference and verify original E15 evidence, if available."""
import csv
import json
import sys
from pathlib import Path

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_e18_statistical_synthesis import (bootstrap_paired_differences,verify_e15,
                                           build_comparisons,run)


def test_paired_bootstrap_identical_differences():
    stats=bootstrap_paired_differences([.1,.1,.1,.1], repetitions=500,seed=12)
    assert stats['mean_difference']==pytest.approx(.1)
    assert stats['lower_ci']==pytest.approx(.1)
    assert stats['upper_ci']==pytest.approx(.1)
    assert stats['wins_a']==4 and stats['ties']==0 and stats['wins_b']==0


def test_paired_bootstrap_mixed_and_reproducible():
    first=bootstrap_paired_differences([.2,-.1,0,.05], repetitions=500,seed=15)
    assert first==bootstrap_paired_differences([.2,-.1,0,.05], repetitions=500,seed=15)
    assert first['wins_a']==2 and first['ties']==1 and first['wins_b']==1


def test_paired_bootstrap_invalid():
    with pytest.raises(ValueError):bootstrap_paired_differences([1.])
    with pytest.raises(ValueError):bootstrap_paired_differences([1.,float('nan')])


def test_e15_source_evidence_validates():
    groups,summary,det,runs,_=verify_e15(ROOT)
    assert len(groups)==27 and len(summary)==81 and len(runs)==1215
    assert all(len(rows['GA'])==15 for rows in groups.values())


def test_e18_comparison_rows(tmp_path):
    metadata=run(ROOT,tmp_path/'report', bootstrap=100, seed=1)
    assert metadata['comparison_rows']==27*4*2
    assert (tmp_path/'report/paired_intervals.png').is_file()
    with (tmp_path/'report/paired_comparisons.csv').open(newline='') as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==216
    # Against a deterministic baseline we report its own evaluation cost.
    assert any(r['method_b']=='greedy' and int(r['evals_method_b'])!=100 for r in rows)
    assert all(int(r['n_seeds'])==15 for r in rows)


def test_no_duplicate_seed_allowed(tmp_path):
    import shutil
    source=tmp_path/'results/E15_scenario_stress'
    source.mkdir(parents=True)
    orig=ROOT/'results/E15_scenario_stress'
    for name in ('runs.csv','summary.csv','deterministic_references.csv','manifest.json'):
        shutil.copyfile(orig/name,source/name)
    with (source/'runs.csv').open(newline='') as f:rows=list(csv.DictReader(f))
    rows[1]['seed']=rows[0]['seed']
    with (source/'runs.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader();writer.writerows(rows)
    with pytest.raises(ValueError,match='Duplicate'):
        verify_e15(tmp_path)
