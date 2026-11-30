# E14 + E15 — update existing project

1. Extract the ZIP **into the current `COMP1805_SensorPlacement` directory**. It has no enclosing folder. Run `git status --short` first; extraction overwrites matching files. The ZIP excludes `.venv`, `.git` and private large CIC-IDS2017 CSVs.
2. `source .venv/Scripts/activate`
3. `python -m pip install -r requirements.txt`
4. `python -m pytest -q`
5. `python scripts/run_e14_e15_evidence_check.py` — expects E15 PASS; E14 PENDING until the **genuine** CSVs are processed.
6. Run E14 on your previously downloaded Monday and Tuesday CIC CSVs with the exact command from `docs/E14_E15_Diagnostic_and_Sensitivity_Guide.md`.
7. Re-run `python scripts/run_e14_e15_evidence_check.py`; E14 can pass if the original file hashes match and outputs verify.
8. `python scripts/run_e15_scenario_stress.py --runs 15 --evaluations 100` to recreate the provided E15 results.

**E15 is new measured computational evidence on historical network graphs, with synthetic security scenarios. E14 has executable code and synthetic-data tests, but the provided ZIP contains no genuine-data-derived E14 metrics.**

The old E11 submission preflight remains applicable for E01–E13; the E14/E15 evidence checker complements it.
