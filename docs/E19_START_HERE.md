# E19 — Three-objective sensor-placement experiment

This is a **full overlay update** for the existing `COMP1805_SensorPlacement` folder. It is **not a new repository**. Existing E01–E18 outputs, source code, tests and supporting report/video/wiki planning files are retained.

## Setup in existing Git Bash / VS Code project

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
git status --short
unzip -o ~/Downloads/COMP1805_E19_MULTI_OBJECTIVE_VERIFIED.zip -d .
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/run_e19_evidence_check.py
```

Review/commit local changes before overwriting existing files. The archived source/data files do **not** include CIC-IDS2017 CSVs or the locally generated E12/E13/E14/E16/E17 genuine-data results; those remain in the existing folder.

## Reproduce E19

```bash
python scripts/run_e19_multiobjective_placement.py \
  --runs 30 --budgets 100 400 --population-size 20 \
  --max-sensors 3 --paths-per-pair 12 --seed-start 51900
python scripts/run_e19_evidence_check.py
```

New outputs: `results/E19_multiobjective/`. Read `docs/E19_Multiobjective_Pareto_Experiment_Guide.md`.

**Scope**: Internet Topology Zoo connectivity is historical; network entry/target roles, route sets and path weights are simulated. Sensor count is an equal-unit-cost proxy. This is NOT a physical testbed or an IDS detection accuracy experiment. E16 genuine-data detection metrics are independent.
