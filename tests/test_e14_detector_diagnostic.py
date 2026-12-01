"""Synthetic CIC-shaped fixtures test E14 mechanics; not scientific measurements."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
S=importlib.util.spec_from_file_location('e14',ROOT/'scripts/run_e14_threshold_diagnostic.py')
assert S and S.loader
m=importlib.util.module_from_spec(S);S.loader.exec_module(m)


def generate(path:Path,n:int,seed:int,attacks:bool):
    rng=np.random.default_rng(seed)
    truth=rng.random(n)<.25 if attacks else np.zeros(n,dtype=bool)
    f=pd.DataFrame({name:rng.normal(loc=truth.astype(float)*(i%4+1),size=n)
                    for i,name in enumerate(m.inspect_columns.__globals__['FEATURES'][:10])})
    f[' Label ']=np.where(truth,'FTP-Patator','BENIGN')
    f.to_csv(path,index=False)


def test_invalid_sweep_levels_rejected():
    for levels in ((.05,.05),(0,.05),(.05,.7),()):
        with pytest.raises(ValueError):m.validate_levels(levels)


def test_monday_thresholds_and_tuesday_only_evaluation(tmp_path):
    train=tmp_path/'Monday-WorkingHours.pcap_ISCX.csv'
    test=tmp_path/'Tuesday-WorkingHours.pcap_ISCX.csv'
    generate(train,450,5,False);generate(test,340,7,True)
    out=tmp_path/'E14'
    record=m.run(train,test,out,sample_size=300,seed=1805,
                 chunk_size=55,min_eval_rows=200,levels=[.01,.05,.2])
    assert record['fit_on'].startswith('Monday')
    assert record['test_rows']==340
    assert record['not_sensor_placement_validation'] is True
    assert len(record['results'])==3
    assert (out/'threshold_sweep.csv').is_file()
    assert (out/'recall_fpr_diagnostic.png').is_file()
    assert (out/'manifest.json').is_file()
    for row in record['results']:
        assert row['tp']+row['fp']+row['tn']+row['fn']==340
    # Thresholds are nested monotone; overall flagged positives must not decrease.
    detected=[r['tp']+r['fp'] for r in record['results']]
    assert detected==sorted(detected)
    assert 0<=record['tuesday_test_roc_auc']<=1
    assert record['results'][1]['monday_target_fpr']==.05
    # E14 does NOT save or deploy a 'best' threshold chosen from Tuesday labels.
    assert 'best_threshold' not in json.loads((out/'manifest.json').read_text())


def test_refuses_same_train_and_eval(tmp_path):
    p=tmp_path/'Monday-WorkingHours.pcap_ISCX.csv'
    generate(p,350,1,False)
    with pytest.raises(ValueError,match='separate'):
        m.run(p,p,tmp_path/'out',sample_size=200)
