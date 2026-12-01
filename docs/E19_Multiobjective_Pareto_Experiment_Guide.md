# E19 — Multi-objective Pareto sensor placement: methodology and evidence guide

## Research question

Can an evolutionary multi-objective search recover near-optimal compromises among **simulated attack-path coverage**, **single-sensor-failure resilience** and **number of deployed sensors**, compared with equal-budget random sampling and exhaustive reference solutions?

This extends the E09 observation that the best nominal-coverage placement need not be the placement most resistant to one sensor failure, and extends E15's sensor-budget experiments from separate scenarios into a *single multi-objective problem*.

## Data and assumptions

Historical undirected network **connectivity** is taken from the attributed Internet Topology Zoo-derived AARNet (19 nodes/24 links), GÉANT 2012 (40/61), and GARR 2012 (61/75 unique links after parallel-link collapse) files. The graph labels, entry/target roles and chosen routes follow the existing E07/E15 scenario definitions. **Entries, defended assets, paths and weights are research simulations, not observed attacks**. For each entry–target pair we consider up to 12 shortest simple paths, with the existing inverse-extra-hop weighting rule. The GARR source includes parallel links collapsed by the project's simple-graph model.

Eligible positions exclude designated entry and target nodes. The deployed sensor count is variable, from **1 to 3**, with *one identical hypothetical unit of deployment cost per sensor*. This is not a quotation for hardware, licensing, staffing or network maintenance.

## Objectives and fitness accounting

For an eligible sensor subset \(S\), define

\[
C(S) = \sum_{p\in\mathcal P} w_p\,\mathbf 1[S\cap p\ne\varnothing],
\qquad\sum_p w_p=1,
\]

\[
R(S) = \min_{s\in S} C(S\setminus\{s\}).
\]

The third objective is \(K(S)=|S|\), a deployment-count cost proxy. Seek **maximise** \(C\) and \(R\), **minimise** \(K\), subject to \(1\le K\le 3\). For one sensor, worst single-failure coverage is zero by definition. No objective uses real CIC-IDS2017 predictions; E16 remains an independent classifier and software-overlay experiment.

A *candidate evaluation* computes coverage for one placement and for each failed-sensor case, so one candidate entails \(K+1\) **coverage subcalculations**. Both methods share 100/400 candidate-evaluation budgets; subcalculations are recorded separately because computational workload varies with the chosen count. Exhaustive oracle effort and deterministic greedy scores are not equal-budget competitors.

## Method comparison

- **NSGA-II-style binary evolutionary algorithm**: feasible variable-cardinality bit mask; initial random count 1–3; tournament selection by nondominated rank and crowding distance; uniform crossover; independent bit mutation; random repair of empty or oversized masks; elitist survivor selection; and an archive of *every evaluated candidate*.
- **Random search baseline**: independent random feasible placements, selecting the number of sensors uniformly from 1–3 and then sampling sensor locations uniformly at that count. It also maintains an all-evaluations Pareto archive.
- **Exact oracle**: exhaustively enumerate *all* sensor combinations for counts 1, 2 and 3 on each benchmark, then determine the unique nondominated **objective triples** (not every equivalent sensor set). Abilene not used for the main expansion.
- **Greedy nominal-coverage reference**: deterministic greedy selection for each fixed count; recorded for interpretation and with its own coverage-call total, not included in equal-budget statistical comparisons.

## Outcome measures

The exact oracle defines a common reference Pareto set. E19 computes a **normalized three-dimensional dominated hypervolume** with axes (nominal coverage, worst single-failure coverage, unit-cost utility) relative to the origin. Each discrete sensor-count slice integrates the area of a 2-D rectangle union. A score of 100% means *the candidate archive covers the exact reference hypervolume* under the stated measure, not 100% network/attack detection. The secondary **exact-front recall** is the fraction of unique exact reference objective triples matched by a run.

Experiments use 30 seed identifiers (51900–51929), on each of three networks at 100 and 400 evaluated placements per method. Matching seed identifiers allow within-scenario paired comparisons but do not produce identical random draws across different algorithms. Exploratory 95% bootstrap intervals (2000 resamples) of per-seed hypervolume-ratio differences are **not adjusted for multiple comparisons**.

## Empirical results from E19 run

| Topology | 100 evaluations: NSGA-II / random | 400 evaluations: NSGA-II / random | Oracle placements enumerated | Unique exact objective triples |
|---|---:|---:|---:|---:|
| AARNet | 94.77% / 88.21% | 100.00% / 95.51% | 377 | 3 |
| GÉANT 2012 | 75.33% / 49.04% | 98.91% / 67.17% | 6,579 | 3 |
| GARR 2012 | 63.75% / 44.39% | 95.59% / 60.97% | 27,775 | 7 |

The table reports **mean percentage of exact Pareto hypervolume recovered**, across 30 runs per cell, *not* weighted attack-path coverage or real IDS attack recall. Raw values, standard deviations, paired intervals, true fronts, and greedy reference scores are in `results/E19_multiobjective/`.

## Interpretation questions for student investigation

1. Why is exact-front hypervolume an informative quality metric when nominal coverage, resilience and deployment count conflict? What information does it omit?
2. Contrast the distinct two-sensor GARR Pareto solutions: can greater resilience require less nominal coverage at the *same* sensor count?
3. Why does the result depend on the simulated route generator and security role selection? What would be necessary to validate against actual operational traffic?
4. Does a shared *candidate count* ensure equal CPU work when more expensive placements require more failure-case calculations?
5. Does the improved multi-objective result imply effective IDS detection? Compare the E16 Friday confusion matrices and the emulated-observation limitation.
6. How would nonuniform, verified deployment costs, correlated sensor failures, adaptive routes or a larger network change the optimisation problem?

## Integrity and verification

`run_e19_evidence_check.py` checks CSV SHA-256 hashes, original derived-topology input hashes, full recorded run keys/budgets, recomputed candidate hypervolumes, exact oracle results and Pareto bounds. `tests/test_e19_multiobjective.py` verifies objective equivalence with the original coverage implementation, determinism, budget enforcement, exact front and tamper detection.

All quoted outcomes are **computational results on historically sourced graph connectivity with hypothetical routes**, not physical-network detection or operational economic cost. Source attribution is in `ATTRIBUTION.md`; no genuine CIC-IDS2017 CSV is packaged.
