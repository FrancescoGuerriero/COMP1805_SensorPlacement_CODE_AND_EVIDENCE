# E24 — Distributionally Robust Sensor Placement

This is the continuation of the ONE canonical `COMP1805_SensorPlacement` project. E01–E23 source and precomputed results remain in place.

## Install into your existing Git Bash project

Before extracting, review the `git status --short` output; the extraction overwrites matching files but does not reset Git.

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
unzip -o ~/Downloads/COMP1805_E24_DISTRIBUTIONAL_ROBUSTNESS_VERIFIED.zip -d .
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/run_e24_evidence_check.py
```

## Reproduce the experiment

```bash
python scripts/run_e24_distributionally_robust.py \
  --runs 15 --evaluations 100 --population-size 20 \
  --paths-per-pair 12 --seed-start 92400 --event-seed 72200 --bootstrap 1000
```

Result folder: `results/E24_distributionally_robust/`.

E24 uses historical graphs + **simulated** routes and disruption events; uncertainty sets represent **assumed** probabilities. It does not measure physical network failures or IDS operational effectiveness. Read `docs/E24_Distributionally_Robust_Placement_Methodology.md` before interpreting results.
