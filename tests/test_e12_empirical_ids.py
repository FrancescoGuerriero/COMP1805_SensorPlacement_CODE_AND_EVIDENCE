"""Checks E12 computation without pretending synthetic fixtures are empirical evidence."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
S=importlib.util.spec_from_file_location('e12_runner',ROOT/'scripts/run_e12_empirical_ids.py')
assert S and S.loader
mod=importlib.util.module_from_spec(S); S.loader.exec_module(mod)


def fixture_csv(path:Path, rows:int, attacks:bool, seed:int):
    rng=np.random.default_rng(seed)
    labels=np.where(rng.random(rows)<.35,'FTP-Patator','BENIGN') if attacks else np.full(rows,'BENIGN')
    strength=(labels!='BENIGN').astype(float)
    frame=pd.DataFrame({x: rng.normal(size=rows)+strength*(0.5 if i%2 else 1.2)
                        for i,x in enumerate(mod.FEATURES[:10])})
    frame[' Label ']=labels
    frame.to_csv(path,index=False)


def test_metric_values_are_derived_from_confusion_matrix():
    m=mod.metric_from_counts(tp=30,fp=10,tn=90,fn=20)
    assert m['observations']==150
    assert m['attack_recall']==.6
    assert m['false_positive_rate']==.1
    assert m['precision']==.75


def test_rejects_same_train_eval_file(tmp_path):
    f=tmp_path/'Monday-WorkingHours.pcap_ISCX.csv'
    fixture_csv(f,300,False,2)
    with pytest.raises(ValueError,match='different'):
        mod.run(f,f,tmp_path/'results.json')


def test_rejects_wrong_day_names(tmp_path):
    f=tmp_path/'train.csv';t=tmp_path/'test.csv'
    fixture_csv(f,300,False,2);fixture_csv(t,300,True,3)
    with pytest.raises(ValueError,match='Monday'):
        mod.run(f,t,tmp_path/'results.json')


def test_cic_fixture_measures_but_is_explicitly_not_placement_evidence(tmp_path):
    train=tmp_path/'Monday-WorkingHours.pcap_ISCX.csv'
    test=tmp_path/'Tuesday-WorkingHours.pcap_ISCX.csv'
    fixture_csv(train,400,False,2)
    fixture_csv(test,350,True,3)
    p=tmp_path/'metrics.json'
    record=mod.run(train,test,p,sample_size=300,chunk_size=50,min_eval_rows=200)
    assert record['metrics']['observations']==350
    assert record['sensor_placement_empirically_validated'] is False
    assert record['metrics']['attack_flows']>0
    assert len(record['training_sha256'])==64
    assert p.is_file()
