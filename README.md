# COMP1805 Sensor Placement — Code and Evidence Submission

This repository is the delivery location for the **COMP1805_SensorPlacement** code-and-experimental-evidence archive. The coursework report, wiki entries and presentation video are submitted separately.

## Submission archive

The verified local archive is named `COMP1805_SensorPlacement_CODE_AND_EVIDENCE.zip` (approximately 458 MB). **It must be attached to a GitHub Release; it is not stored in the Git history.** Download the ZIP from this repository's **Releases** section once uploaded. A GitHub Release asset is used because the ZIP exceeds GitHub's normal Git file-size limit.

The archive contains Python source, E01–E25 experiment scripts, tests, graph topologies, saved results and figures, and local CIC-IDS2017 CSV inputs. Check the dataset redistribution terms before publishing the archive to this public repository.

## Recorded validation (30 November 2026)

The author reported running the following checks from a freshly extracted copy of the package in a new Python virtual environment:

- `python -m pytest -q`: **171 passed**
- `python scripts/run_e23_evidence_check.py`: **PASS** — 360 runs
- `python scripts/run_e24_evidence_check.py`: **PASS** — 405 runs
- `python scripts/run_e25_evidence_check.py`: **PASS** — 225 runs

These are local validation results, not independent live-network security validation. Network topologies are historical; attack scenarios, route weights and many disruption parameters are simulated. A GitHub Release upload and archive checksum verification must still be completed.

## Reproduction

Extract the release ZIP, enter its project directory, and run:

```bash
py -3 -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/run_e23_evidence_check.py
python scripts/run_e24_evidence_check.py
python scripts/run_e25_evidence_check.py
```

See the archive's own `README.md` and `ATTRIBUTION.md` for experiment instructions, dataset provenance and modelling limitations.

Development repository: https://github.com/FrancescoGuerriero/COMP1805_SensorPlacement
