# E16 — detector improvement + sensor visibility follow-up

**Do not extract into a new Git repository.** Update your canonical existing `COMP1805_SensorPlacement` folder; your authentic CSVs and local E12–E14 results will not be included in this ZIP.

## 1 — Ensure all eight original CSVs are extracted

Dataset folder currently used on Windows:
`data/cicids2017/MachineLearningCSV/MachineLearningCVE/`

If you only extracted Monday and Tuesday, extract the additional Wednesday, Thursday and Friday files from `MachineLearningCSV.zip`. Example Git Bash commands:

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
unzip -l data/cicids2017/MachineLearningCSV.zip | grep -E '(Wednesday|Thursday|Friday).*\.csv'
# Only extract these if absent; this may create a nested folder depending on ZIP layout.
unzip -o data/cicids2017/MachineLearningCSV.zip '*Wednesday*csv' '*Thursday*csv' '*Friday*csv' -d data/cicids2017/
find data/cicids2017 -type f -iname '*.csv'
```

The model searches recursively, so you don't need to move every file to the same folder if all eight can be found beneath `data/cicids2017/`.

## 2 — Verify code

```bash
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

## 3 — Fit and evaluate independent-day IDS

```bash
python scripts/run_e16_supervised_ids.py --data-dir data/cicids2017
```

Produces `results/E16_supervised_ids/day_metrics.csv`, `per_file_metrics.csv`, `feature_importance.csv`, `manifest.json`, and a locally fitted `model.joblib`.

## 4 — Fair matched-Friday comparison

```bash
python scripts/run_e16_iforest_reference.py \
  --monday-csv data/cicids2017/MachineLearningCSV/MachineLearningCVE/Monday-WorkingHours.pcap_ISCX.csv
```

If Monday is in another nested subfolder, update that command's path according to `find`.

## 5 — Re-run sensor deployment with the supervised detector

```bash
python scripts/run_e16_supervised_overlay.py --flows-per-class 100
python scripts/run_e16_evidence_check.py
```

The overlay is **localhost software traffic**, not observed traffic/alerts from AARNet/GÉANT/GARR network operators. E12/E13 outputs are not modified.

## Important

If the full Friday recall remains low, **do not edit labels or pick thresholds on Friday to make it look better**. Report that finding, assess domain shift and keep the sensor-placement evidence separate. The supervised model is an additional baseline; it does not replace the Natural Computing optimisation work.
