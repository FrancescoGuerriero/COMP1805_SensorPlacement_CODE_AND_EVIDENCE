# E16 — A supervised IDS test with independent Friday evaluation

**Role in COMP1805:** an additional *detector* experiment following the poor performance of unsupervised E12–E14. This does not change BPSO or GA optimisation, and does not demonstrate live placement effectiveness on AARNet, GÉANT, or GARR.

## Falsifiable questions

1. Can a fixed supervised Random Forest identify malicious **flow records** more effectively than a Monday-fitted unsupervised Isolation Forest when **both are tested on the same Friday CIC-IDS2017 files**?
2. When a fitted detector is attached to sensor positions in a localhost TCP topology emulator, are residual misses caused mostly by **route bypass** or by **classification error despite observed telemetry**?
3. Does the outcome vary by topology and sensor set (GA, BPSO, random or greedy)?

## Separation of data and model selection

| Partition | Original CIC-IDS2017 CSV(s) | Purpose |
|---|---|---|
| Training | Tuesday, Wednesday | Binary labelled supervised model fit; capped **balanced reservoir sample per class per day** |
| Calibration / validation | Both Thursday files | 95th percentile of **benign** predicted attack probabilities defines a pre-declared target 5% FPR; labelled Thursday attack records are measured, not used to select parameters |
| Final test | All three Friday files | **Complete records**; *never sampled, trained on, or used to select the threshold*. Friday was not used for prior E12–E14 diagnostic work |
| Unsupervised matched-day reference | Monday benign-only | Isolation Forest fit and calibration using Monday, then full Friday assessment; compare on the **same test data** |

The `Label` column is **never an input feature**. Models share the 17 predeclared numeric E12 features (or their common subset), with missing/infinite values handled by a median imputer fitted on the training split only. Binary `BENIGN` versus non-`BENIGN` labels classify attack types collectively. This is **not** a multiclass or novel-attack recognition claim.

Model parameters are fixed before inspecting Friday labels: Random Forest 100 trees, max depth 18, minimum leaf 3, sqrt feature subsampling, balanced class weights, deterministic seed. The class-balanced **training** sample is not a realistic prevalence estimate; the complete **Friday test** preserves actual source prevalence.

Caution: Tuesday was previously explored in E12–E14 and is reused here as **training**, not as a new test set. Different days contain different types of attacks. Friday is independent in day/time, but this does **not guarantee** independence of all duplicated flows or robustness to future conditions. Use Friday exactly once for confirmatory reporting; do not tune the classifier repeatedly against its results.

## Reproducible empirical commands

From the existing project root, with virtual environment activated:

```bash
python scripts/run_e16_supervised_ids.py --data-dir data/cicids2017
python scripts/run_e16_iforest_reference.py
python scripts/run_e16_supervised_overlay.py --flows-per-class 100
python scripts/run_e16_evidence_check.py
```

Place the original Monday–Friday machine-learning CSVs anywhere beneath `data/cicids2017/`; the detector runner searches recursively. All 8 original daily CSV files are necessary for the complete reference comparison (7 for supervised E16, plus Monday for Isolation Forest).

## What the outputs mean

`results/E16_supervised_ids/` contains the locally trained model, SHA-256 recorded input files, exact day assignments, metrics for complete Thursday/Friday flows, per-file confusion counts, and feature importance (associational only; not causal). A separate optional `iforest_friday_reference.json` reports the original unsupervised detector on **the same Friday files**.

`results/E16_supervised_overlay/` contains real localhost TCP relay receipts of **sampled Friday flow-feature vectors**, deployment-specific visibility and alerts, route manifests, false-negative decomposition, and plots. Labels remain outside TCP frames, and model scoring occurs on decoded relay observations. The overlay sample deliberately balances 100 benign and 100 attack feature records; its precision/FPR should not be treated as production prevalence metrics.

The overlay routes are **unweighted shortest paths chosen between simulated entry and target roles**. CIC-IDS2017 flows do not have observed routes through the historic provider topologies. Results therefore test software wiring and controlled observability, *not* physical routing or operator IDS.

## Scientific interpretation checklist

- Compare RF and IF **on Friday**, not RF Friday versus E12 IF Tuesday.
- Report attack recall, precision, F1, false-positive rate, ROC AUC, attack/benign counts and per-Friday-file breakdown. Report failures, too.
- For each method and network, verify `false negatives = missed due to no deployed sensor on recorded route + observed but unflagged attacks`.
- Do not call parameter tuning or post hoc threshold selection on Friday confirmatory evaluation.
- If Friday recall is still weak, that is a meaningful **out-of-day attack-family shift** limitation. Do not alter test labels, report only strong attack subsets, or silently drop difficult files.
- E16 remains ancillary to the COMP1805 **Natural Computing optimisation** contribution. E07–E09/E15 retain priority for the report.
- Original CIC-IDS2017 datasets are not redistributed in the archive. The local test suite uses **synthetic records solely to check code correctness**, never to imply real-world detection scores.
