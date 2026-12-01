# COMP1805 — E14 and E15 methodology and interpretation guide

## Research boundaries

The COMP1805 core experiment is **cost-constrained placement of cybersecurity sensors** on real historical network *connectivity* graphs from Internet Topology Zoo. The entry nodes, protected assets, candidate routes and assumed route weights are synthetic. E13 verifies traffic-feature visibility in a local TCP overlay but **does not validate live deployments on the historical physical networks**.

E14 is deliberately a **separate detector diagnostic** on the genuine CIC-IDS2017 flows. It does not establish placement validity. E15 extends the sensor-placement optimisation, and continues to measure **simulated weighted path coverage**, not IDS detection rate.

## E14: Why is Isolation Forest recall close to zero?

The existing E12 experiment trains an unsupervised Isolation Forest on sampled Monday benign traffic and calibrates a default anomaly threshold on held-out Monday benign flows. On the user's genuine data E12 reported Tuesday attack recall around 0.7% and FPR 6.3%; E13 likewise produced 0–1% end-to-end recall on selected sampled flows.

E14 holds the model configuration and Monday split fixed. It **predeclares six Monday-only benign calibration FPR targets**: 1%, 2.5%, 5%, 10%, 20%, and 30%. A flow is predicted malicious if its anomaly score is lower than the threshold:

`predict_attack = (decision_function(X) < quantile(Monday_heldout_scores, target_FPR))`

Tuesday flows are evaluated at every previously chosen threshold, with the following recorded:

* Attack recall, false-positive rate, precision, F1, TP, FP, TN and FN.
* Score distribution summary separately for Tuesday benign and attack labels.
* Tuesday attack-vs-benign ROC AUC (a descriptive **separability diagnostic**).
* The exact dataset SHA-256 digests, model seed, selected columns and training/calibration/test sizes.

**Protocol:** Monday is used for model training and benign threshold calibration. The Tuesday labels are used only for descriptive held-out test metrics. The six thresholds are compared **post hoc**, so the highest-scoring Tuesday threshold must not be treated as an independently validated selection. Confirm any chosen threshold on another held-out day or data source. The model may be fundamentally uninformative if benign and malicious anomaly scores overlap strongly; more generous thresholds can increase alerts without making the method effective.

**Local CIC dataset needed:**

```bash
python scripts/run_e14_threshold_diagnostic.py \
  --train-csv 'data/cicids2017/MachineLearningCSV/MachineLearningCVE/Monday-WorkingHours.pcap_ISCX.csv' \
  --eval-csv 'data/cicids2017/MachineLearningCSV/MachineLearningCVE/Tuesday-WorkingHours.pcap_ISCX.csv'
```

This produces `results/E14_detector_diagnostic/threshold_sweep.csv`, `manifest.json`, and `recall_fpr_diagnostic.png`. The original dataset is **not distributed** inside the project archive. Until the genuine-data command is run, no E14 measured performance claim can be made.

## E15: Placement-model sensitivity and deployment cost

We use unchanged GA, BPSO and random-search optimisers; every run has a fixed budget of **100 fitness evaluations**. E15 changes only two **scenario conditions**:

* Maximum deployed sensors `k` = 1, 2 and 4.
* Maximum candidate *shortest simple paths* per entry–target pair = 2, 6 and 12.

Three historical graphs, 15 independent seeds per configuration, and three stochastic methods yield `3 × 3 × 3 × 15 × 3 = 1,215` runs, with 121,500 optimiser fitness evaluations. Greedy and exact enumeration are separate deterministic **references** with explicitly reported evaluation counts, not equal-budget competitors. Exact enumeration is attempted only if the feasible search space is <= 2,000 placements, otherwise the oracle is *not evaluated* (blank cell, never an assumed optimum).

After optimisation, each placement is additionally scored on a **16-paths-per-pair expanded scenario**, where entries, targets and k remain unchanged. This is an illustrative **routing-set perturbation**. It shares many paths with the optimisation condition; it is not an independent test set or adversarial traffic observation. Extra scoring is excluded from the optimisation budget and identified separately.

**Precomputed E15 outputs in the archive:**

* `results/E15_scenario_stress/runs.csv` — every seed, algorithm, placement and two scores.
* `results/E15_scenario_stress/summary.csv` — means, sample standard deviations and exact hits when enumerated.
* `results/E15_scenario_stress/deterministic_references.csv` — greedy and exact reference placements, coverage and evaluation costs.
* `results/E15_scenario_stress/sensitivity.png` — network×budget×route-cap coverage comparison.
* `results/E15_scenario_stress/manifest.json` — dataset hash, seeds, scenario rules and evaluation budgets.

Reproduce with:

```bash
python scripts/run_e15_scenario_stress.py \
  --runs 15 --evaluations 100 --population-size 20 \
  --sensor-budgets 1 2 4 --path-caps 2 6 12 \
  --stress-path-cap 16 --seed 91805
```

Use `--runs 30` for more repetition, but keep results in a separate `--output-root` or retain copies of the 15-run results, and do not confuse the two datasets.

### Questions for your own critical analysis

1. Does a larger sensor budget reduce differences between heuristics because coverage is saturating?
2. Does changing route enumeration alter which placements are preferred? Why might re-normalising weights between different path caps change objective values?
3. On GARR with k=1, random search may outperform GA/BPSO at a small evaluation budget; what does this say about optimiser bias?
4. On AARNet with k=4 and cap=12, greedy is below the exact optimum; which assumption previously made greedy appear universally optimal?
5. Is there evidence from the recorded runs of a general win for Natural Computing over greedy? **Do not claim one without showing equal budgets and uncertainty.**
6. Why can topology simulation and localhost telemetry not establish effective intrusion detection on a live provider network?

## Academic integrity and reporting

These scripts, test fixtures and evidence tables support your own report and critical interpretation. Do not present simulated test-fixture performance as CIC-IDS2017 results. Do not claim that selecting the best Tuesday threshold after inspecting its test metrics is an unbiased final estimate. Cite the Topology Zoo source and original CIC dataset description in your own bibliography, and disclose your use of AI assistance according to the COMP1805 brief.
