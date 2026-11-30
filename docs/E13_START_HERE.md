# E13 — Direct instrumented observations in a **software-emulated** topology

This stage adds an optional evidence experiment to E01–E12. It does **not**
certify real sensor deployments on the historical AARNet/GÉANT/GARR networks.

## 1. Install / verify

From your existing **Git Bash** project directory:

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

## 2. Use the two genuine CIC-IDS2017 files already downloaded

They are under your established nested folder:

```
data/cicids2017/MachineLearningCSV/MachineLearningCVE/
  Monday-WorkingHours.pcap_ISCX.csv
  Tuesday-WorkingHours.pcap_ISCX.csv
```

Run:

```bash
python scripts/run_e13_overlay_validation.py \
  --train-csv "data/cicids2017/MachineLearningCSV/MachineLearningCVE/Monday-WorkingHours.pcap_ISCX.csv" \
  --eval-csv "data/cicids2017/MachineLearningCSV/MachineLearningCVE/Tuesday-WorkingHours.pcap_ISCX.csv" \
  --flows-per-class 100 --train-size 6000

python scripts/run_e11_submission_preflight.py
```

Check `results/E13_overlay_validation/summary.csv`,
`attack_visibility.png`, `attack_recall.png`, and the individual per-topology
`hop_observations.csv` and `sensor_observations_and_alerts.csv`.

## 3. What warning changes?

- `Observed Topology Zoo-based sensor/IDS overlay` becomes **PASS** only when
  measured local TCP traces, original labelled-flow inputs, hashes, alert-source
  provenance and confusion matrices pass E13 verification.
- `Live physical-network placement validation` is recorded as **LIMITATION / NOT PERFORMED** because the
  historical networks were not actually instrumented. This is an explicit scope limitation rather than a failed software test,
  and it is NEVER a PASS. Historical-operator access and actual IDS telemetry
  would be necessary for direct physical-network validation.

Read `docs/E13_Measured_TCP_Overlay_Validation.md` before making coursework
claims. Do not call these tests direct observation on a live network.

## 4. Validate the completed experiment and diagnose detection failures

The overlay uses sampled CIC-IDS2017 *features*, not original packets.
If E13 attack recall is low (for example 0–1%), run:

```bash
python scripts/run_e13_results_diagnostic.py
python scripts/run_e11_submission_preflight.py
```

The diagnostic requires E13 hashes and route/alert checks to pass. It writes
`results/E13_interpretation/diagnostic_summary.csv` and prints how many
attacks were missed because they did not reach a virtual sensor, versus
how many reached a sensor but were not flagged by the detector. Do not
interpret a high visibility rate as high IDS detection accuracy.
