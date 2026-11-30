# COMP1805 E18 — Paired uncertainty synthesis

E18 is a **re-analysis of recorded E15 experiment runs**, not a new optimiser or a claim of operational intrusion detection. The existing E01–E17 project is preserved.

## Update the one existing Windows project

From VS Code Git Bash, review your local changes before any ZIP overwrite:

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
git status --short
unzip -o ~/Downloads/COMP1805_E18_PAIRED_EVIDENCE_VERIFIED.zip -d .
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e18_statistical_synthesis.py
```

Read `results/E18_paired_uncertainty/two_sensor_case_studies.csv` and `paired_intervals.png`. The original E15 recorded per-run results are unchanged.

**Important:** Real-data E17 has not been run in this delivered environment because CIC-IDS2017 CSVs and local E16 generated results reside only on the Windows workstation. Continue on that workstation with:

```bash
python scripts/run_e17_postrun_audit.py --class-breakdown
```

Inspect the generated `results/E17_postrun_audit/` directory. Do not claim any E17 attack-class metrics before this succeeds. The attached reports are for learning and evidence-checking: write your own assessed report and interpret the results critically under your module's AI-use rules.
