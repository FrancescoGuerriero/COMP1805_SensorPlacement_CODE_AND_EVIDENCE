# COMP1805 E17 — What to do next

Keep your existing Windows VS Code project. Extract this ZIP into that same root only after checking `git status --short` and ensuring you do not have uncommitted edits that the ZIP will overwrite. The original downloaded CIC-IDS2017 CSVs and locally generated E16 results are **not included or deleted** by this archive.

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
unzip -o ~/Downloads/COMP1805_E17_POSTRUN_AUDIT.zip -d .
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e17_postrun_audit.py --class-breakdown
```

Inspect `results/E17_postrun_audit/per_attack_label_detection.csv`, `paired_placement_intervals.csv`, `overlay_failure_decomposition.csv`, and `day_shift.csv`. A `PASS` from the source E16 verification does *not* establish field performance.

Caution: Do not retrain or recalibrate on Friday. The short university deadline makes your report, wiki evidence, video, and submissions more urgent than further optimiser expansion.
