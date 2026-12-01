"""E16 tests use generated artificial flows ONLY, never genuine CIC measurements."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(ROOT/'src'))
from run_e12_empirical_ids import FEATURES
from run_e16_supervised_ids import DAY_FILES,run as train,locate_original_files
from run_e16_iforest_reference import run as iforest
from run_e16_supervised_overlay import run as overlay
from run_e16_evidence_check import check_detector,check_overlay
from sensorplacement.supervised_ids import validate_day_splits, sample_stratified


def fake_source(folder:Path, n:int=240):
    for j,name in enumerate(['Monday-WorkingHours.pcap_ISCX.csv'] +
                            sum(DAY_FILES.values(), [])):
        rng=np.random.default_rng(9000+j)
        if name.startswith('Monday'):
            labels=np.zeros(n,dtype=int)
        else:
            labels=np.arange(n)%2
        data={feature:rng.normal(loc=0,scale=1,size=n)+labels*2.4
              for feature in FEATURES}
        # Some columns intentionally contain missing numeric cells to exercise
        # train-only median imputation and finite transport feature values.
        data['Flow Duration'][::19]=np.nan
        df=pd.DataFrame(data)
        df['Label']=np.where(labels,'FTP-Patator','BENIGN')
        df.to_csv(folder/name,index=False)


def test_enforces_day_isolation_and_unique_files(tmp_path):
    fake_source(tmp_path)
    groups=locate_original_files(tmp_path)
    paths=validate_day_splits(groups['training'],groups['validation'],groups['test'])
    assert len(paths)==7
    with pytest.raises(ValueError,match='Wrong-day'):
        validate_day_splits(groups['test'],groups['validation'],groups['training'])
    with pytest.raises(ValueError,match='Duplicate'):
        validate_day_splits(groups['training']*2,groups['validation'],groups['test'])


def test_stratified_sampling_excludes_class_label_from_features(tmp_path):
    fake_source(tmp_path)
    row, counts=sample_stratified([tmp_path/DAY_FILES['training'][0]],
                    list(FEATURES),30,seed=7,chunk_size=50)
    assert set(row['__truth_attack'])=={0,1}
    assert len(row)==60
    assert 'Label' not in row.columns
    assert counts['ATTACK']>30 and counts['BENIGN']>30


def test_supervised_model_friday_and_matched_day_baseline(tmp_path):
    fake_source(tmp_path)
    out=tmp_path/'results/E16_supervised_ids'
    m=train(tmp_path,out,per_class=35,chunk_size=65,seed=6,
            n_estimators=12,min_test_rows=20)
    assert set(m['source_files_by_partition'])=={'training','validation','test'}
    assert m['friday_test_metrics']['observations']==720
    assert m['friday_test_metrics']['f1']>.5  # deliberately separable artificial fixture
    assert 'Label' not in m['feature_names']
    status,detail=check_detector(tmp_path)
    assert status=='PASS',detail
    baseline=iforest(model_root=out,monday_file=tmp_path/'Monday-WorkingHours.pcap_ISCX.csv',
                     output_file=out/'iforest_friday_reference.json',sample_size=200,chunk_size=60)
    assert baseline['friday_metrics']['observations']==720
    assert baseline['no_friday_training_or_threshold_selection'] is True
    # A tampered source file must fail integrity validation, regardless of test performance.
    with (tmp_path/DAY_FILES['test'][0]).open('a') as f:f.write('\n')
    status,_=check_detector(tmp_path)
    assert status=='FAIL'


def test_supervised_overlay_observes_only_received_sensor_features(tmp_path):
    fake_source(tmp_path)
    out=tmp_path/'results/E16_supervised_ids'
    train(tmp_path,out,per_class=35,chunk_size=65,seed=6,n_estimators=12,min_test_rows=20)
    overlay_dir=tmp_path/'results/E16_supervised_overlay'
    mf=overlay(model_root=out,output_root=overlay_dir,
               flows_per_class=15,chunk_size=60,seed=121)
    assert set(mf['per_topology'])=={'Aarnet','Geant2012','Garr201201'}
    topodir=tmp_path/'data/topologies';topodir.mkdir(parents=True)
    for name in mf['per_topology']:
        shutil.copyfile(ROOT/'data/topologies'/f'{name}_derived.json',topodir/f'{name}_derived.json')
    status,detail=check_overlay(tmp_path)
    assert status=='PASS',detail
    assert 'NOT live physical-network' in detail
    summary=pd.read_csv(overlay_dir/'summary.csv')
    assert len(summary)==12
    assert (summary.attacks_missed_route+summary.attacks_missed_detector+summary.true_positives==15).all()
    assert 'attack_probability' in pd.read_csv(overlay_dir/'Aarnet/sensor_observations_and_alerts.csv')
    # Failed integrity means no PASS even when a plot still exists.
    f=overlay_dir/'Aarnet/per_flow_results.csv'
    f.write_text(f.read_text()+'\n')
    status,detail=check_overlay(tmp_path)
    assert status=='FAIL',detail


def test_missing_real_data_never_produces_empirical_pass(tmp_path):
    assert check_detector(tmp_path)[0]=='PENDING'
    assert check_overlay(tmp_path)[0]=='PENDING'
    with pytest.raises(FileNotFoundError,match='Missing original'):
        train(tmp_path,tmp_path/'results/E16_supervised_ids',per_class=25,chunk_size=50)
