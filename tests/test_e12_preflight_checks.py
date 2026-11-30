from pathlib import Path
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('e11', ROOT/'scripts/run_e11_submission_preflight.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

def test_no_empirical_metrics_does_not_clear_warning(tmp_path):
    # Evidence absence must be tested in an isolated empty project, not the
    # actual working directory (which may contain a valid E12 run).
    s,d=mod.empirical_id_check(tmp_path)
    assert s=='WARN'
    assert 'No labelled-flow IDS experiment' in d

def test_empirical_record_without_raw_input_stays_warning(tmp_path):
    p=tmp_path/'results/E12_empirical_ids/metrics.json';p.parent.mkdir(parents=True)
    p.write_text('{"experiment_id":"E12_empirical_flow_ids", "status":"measured_on_labelled_flows", "metrics":{}, "training_file":"missing.csv", "evaluation_file":"absent.csv"}')
    assert mod.empirical_id_check(tmp_path)[0]=='WARN'

def test_simulated_placement_warning_is_preserved():
    checks=mod.evaluate(ROOT)
    keyed={c['check']:c['status'] for c in checks}
    # The overlay status depends on whether the student has already run E13.
    assert keyed['Observed Topology Zoo-based sensor/IDS overlay'] in {'WARN','PASS'}
    assert keyed['Live physical-network placement validation']=='LIMITATION'
    physical=next(c['detail'] for c in checks if c['check']=='Live physical-network placement validation')
    assert 'NOT PERFORMED' in physical and 'no field-performance claim' in physical
