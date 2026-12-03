"""E26–E28 schema and calculation tests (fixtures are artificial, not field results)."""
from __future__ import annotations
import csv
import importlib.util
from pathlib import Path
from datetime import datetime, timedelta, timezone
import pytest

ROOT=Path(__file__).resolve().parents[1]

def stage(name):
    p=ROOT/"scripts"/name
    spec=importlib.util.spec_from_file_location(name.removesuffix(".py"),p)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def csv_file(path,headers,rows):
    with path.open("w",newline="",encoding="utf8") as fh:
        w=csv.writer(fh);w.writerow(headers);w.writerows(rows)
    return path

def test_e26_rejects_absent_capture_and_invalid_paths(tmp_path):
    e=stage("run_e26_packet_visibility.py")
    topo=ROOT/"data/topologies/Abilene_derived.json"
    manifest=csv_file(tmp_path/"events.csv",
        ["event_id","entry","target","path_nodes","label"],
        [["sample0001","0","2","0;2","attack"]])
    with pytest.raises(ValueError,match="capture"):
        e.evaluate(manifest,topo,{})
    capture=tmp_path/"node0.pcap";capture.write_bytes(b"test-fixture-non-pcap")
    # Stub extractor is intentional: no PCAP validity or real observations are
    # asserted by this unit test. Real execution requires TShark + actual PCAP.
    rows,meta=e.evaluate(manifest,topo,{"0":capture},extractor=lambda _:{"sample0001"})
    assert rows[0]["measured_visible"]==1
    assert rows[0]["predicted_visible"]==1
    assert meta["status"]=="MEASURED_PACKET_CAPTURE_ANALYSIS"
    invalid=csv_file(tmp_path/"invalid.csv",
        ["event_id","entry","target","path_nodes","label"],
        [["sample0001","0","2","0;9;2","attack"]])
    with pytest.raises(ValueError,match="Invalid recorded path"):
        e.evaluate(invalid,topo,{"0":capture},extractor=lambda _:set())

def test_e27_detection_confusion_matrix_and_visibility(tmp_path):
    e=stage("run_e27_joint_detection.py")
    truth=csv_file(tmp_path/"truth.csv",["event_id","label"],[
        ["sample0001","attack"],["sample0002","attack"],["sample0003","benign"],["sample0004","benign"]])
    captured=csv_file(tmp_path/"obs.csv",["event_id","measured_visible","observed_sensors"],[
        ["sample0001","1","1"],["sample0002","0",""],["sample0003","1","1"],["sample0004","1","1"]])
    alerts=csv_file(tmp_path/"alerts.csv",["event_id","sensor_id","alert"],[
        ["sample0001","1","1"],["sample0003","1","1"]])
    result=e.evaluate(truth,captured,alerts)
    m=result["metrics"]
    assert (m["tp"],m["fp"],m["fn"],m["tn"])==(1,1,1,1)
    assert m["precision"]==.5 and m["attack_recall"]==.5 and m["f1"]==.5
    assert m["attack_visibility_recall"]==.5
    bad=csv_file(tmp_path/"bad_alert.csv",["event_id","sensor_id","alert"],[["sample0002","1","1"]])
    with pytest.raises(ValueError,match="never observed"):
        e.evaluate(truth,captured,bad)

def test_e28_chronological_calibration_and_provenance(tmp_path):
    e=stage("run_e28_empirical_outages.py")
    times=[(datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(days=i)).isoformat() for i in range(10)]
    source=csv_file(tmp_path/"outages.csv",["timestamp_utc","link_u","link_v","failed","source_id"],[
        [t,"0","1",int(i in (1,5,8)),"TEST_FIXTURE_NOT_EMPIRICAL"] for i,t in enumerate(times)])
    result=e.evaluate(source,ROOT/"data/topologies/Abilene_derived.json",.7)
    assert result["status"]=="EXTERNAL_OBSERVATION_CALIBRATION"
    assert result["per_link"][0]["train_intervals"]==7
    assert result["per_link"][0]["test_intervals"]==3
    assert result["per_link"][0]["train_failure_count"]==2
    assert result["per_link"][0]["probability_laplace"]==pytest.approx(3/9)
    invalid=csv_file(tmp_path/"invalid.csv",["timestamp_utc","link_u","link_v","failed","source_id"],[
        [t,"0","1",0,""] for t in times])
    with pytest.raises(ValueError,match="source_id"):
        e.evaluate(invalid,ROOT/"data/topologies/Abilene_derived.json")
