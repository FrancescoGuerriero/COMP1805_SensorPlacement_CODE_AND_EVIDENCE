# Reproducibility and handover checklist — E01–E25

## On Windows 11, VS Code / Git Bash

Run from the **existing** project root, not from the `docs` directory:

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement

# Inspect modifications first; extract only after preserving any important local work
git status --short

# To install just the rebuilt documentation folder
unzip -o ~/Downloads/COMP1805_Rebuilt_Documentation_E01_E25.zip -d .

source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/run_e23_evidence_check.py
python scripts/run_e24_evidence_check.py
python scripts/run_e25_evidence_check.py
python docs/check_docs.py
```

The canonical E25 clean-package benchmark was **163 passing tests**, plus PASS for E23–E25 audits. A working tree with extra older tests may have a different total. This docs-only archive **does not change code** and therefore cannot by itself fix an old audit implementation on disk; use the complete E25 project package if those code changes are missing.

## Rebuild main experimental figures (if needed)

```bash
python scripts/run_e25_report_figures.py
```

E25 full run, more expensive:

```bash
python scripts/_prepare_e25_topologies.py
python scripts/run_e25_ood_validation.py --runs 15 --evaluations 100 --population-size 20 --paths-per-pair 12 --seed-start 92500 --event-seed 72500 --bootstrap 1000
python scripts/run_e25_evidence_check.py
```

**No rerun is needed** merely to consult archived `results/` charts. Rerunning may overwrite local evidence; back up before doing so.

## Key data integrity rules

1. Historical network edges are real *descriptions* from topology archives; threat endpoints, routes, candidate weights and failures are simulated.
2. A path coverage fraction is not a classifier true-positive rate. Friday E16 detection used separate labelled CIC-IDS2017 data.
3. Compare stochastic methods at consistent declared fitness evaluation budgets. Distinguish candidate evaluations from per-scenario coverage calls.
4. If a simulation disconnects an entry–target pair, keep its original demand in the denominator (zero observable coverage).
5. Document hold-out reuse in E22–E24; E25 uses different topology records and constructed new disruption cases, but is not operational field validation.
6. Do not imply that E17 reruns or changes the Friday test threshold after observing Friday labels.

## Project deliverables located outside `docs/`

- `report/COMP1805_Complete_Experimental_Research_Dossier.pdf` / `.docx` / `.md`
- `report/latex/COMP1805_Report_Working_Draft.tex` + `references.bib`
- `video/COMP1805_E01-E25_Four_Minute_Video_Script.md`
- `wiki/COMP1805_E25_Weekly_Wiki_Entry.md`

The report, LaTeX document and wiki files are **draft/study artifacts**. Follow the actual module instructions, revise the assessed content independently, verify citations and declare AI assistance truthfully. Before uploading, verify the course portal's deadline and the correct submission requirements.
