# E22 experimental methodology — pre-deployment scenario-based optimisation

## Scope and distinction from E20/E21

E20 and E21 evaluate adaptive *post-disruption* reconfiguration, which uses the changed event as input and incurs a new search budget. E22 chooses sensors **before** the held-out disruptions and never repositions them when the test events happen. This tests the ability of an explicitly scenario-based planning objective to generalise within the simulator.

Historical connectivity: the three Internet Topology Zoo-derived graph files. Hypothetical inputs: entry points, protected assets, traffic routes and weights, link cuts, role of sensors, and event selection. Neither empirical failure frequencies nor IDS effectiveness on actual provider networks is inferred.

## Fixed input and split

Each topology uses the previously documented E07 scenario entry/asset node sets and sensor budget: AARNet 3 of 13 eligible, GÉANT 2 of 34, GARR 2 of 55, with up to 12 shortest simple candidate routes per entry/target pair.

A deterministic split is declared before the current E22 optimiser runs:

| Split | Number | Scenario source |
|---|---:|---|
| Training | 1 | Nominal, no event |
| Training | 3 | E20 high-usage nonbridge link outages |
| Training | 2 | E21 single-bridge cuts |
| Held-out | 3 | E20 uniform-sampled nonbridge outages |
| Held-out | 2 | E20 alternate route selection shifts |
| Held-out | 2 | E21 two-link cuts |
| Held-out | 1 | E21 three-link cascade |

There are 6 training and 8 held-out scenarios per topology. E21 keeps the original nine security-demand pairs in the denominator, assigning zero coverage to disconnected pairs. The event split is deterministic but *not random stratified*; test events can be more severe and of different kinds than training events. Its distribution shift is therefore intentional and should be acknowledged. Selected E20 high-usage and E21 bridge events are designed stress cases, **not sampled field failure frequencies**.

## Risk objective

Let $C_j(S)$ be simulated weighted attack-path coverage on the $j$th scenario for deployment $S$. All scenarios receive **equal experimental weight**, not an estimated failure probability. Define

\[
L_{0.25}(S) = \frac{1}{\lceil 0.25m \rceil}
  \sum_{j=1}^{\lceil 0.25m\rceil} C_{(j)}(S),
\]

where $C_{(1)} \leq \dots \leq C_{(m)}$ are the ordered coverage outcomes. E22 maximises

\[
J(S) = 0.65\,\overline C(S) + 0.35\,L_{0.25}(S),
\quad |S|=k.
\]

The lower-tail mean is a finite-sample, equally-weighted CVaR-like criterion for maximising coverage; it is **not** a claim about real-world expected loss or financial value at risk. The 0.65/0.35 weights are predeclared modelling choices, not tuned on held-out performance.

## Methods and budgets

- GA risk-aware, BPSO risk-aware and best-of-N random risk-aware: 100 candidate fitness evaluations per independent seed (20 seeds).
- GA and BPSO nominal: 100 candidate evaluations, optimise the original single-scenario coverage objective.
- GA and BPSO cost-matched nominal controls: **600 candidate evaluations**, because the risk-aware variant requires **6 scenario coverage calls** per objective evaluation. This is an approximate equalisation of scenario-coverage *call counts*, not actual CPU wall-time or an exact equalisation of work.
- Deterministic greedy risk/nominal reference scores and exhaustive oracles are computed separately. Nominal and risk-aware greedy require different numbers of calls. Exact holdout optima are post-hoc benchmarks and are never used by the learning algorithm.

Fitness budget counts every candidate evaluation, including repeated placements. GA elite survivors reuse existing fitness, as in the original implementation. In the risk variant, `PlacementResult.weighted_coverage` stores the scalar objective, not the nominal coverage; outputs label them separately. Testing calls to score the resulting placement on eight held-out events are excluded from search budget.

## Outputs and reproducibility

`runs.csv` stores each placement and raw scenario scoring calls; `summary.csv` stores per-topology mean and sample standard deviation; `paired_bootstrap.csv` contains 1,000 same-seed resampling replicates, 95% exploratory confidence intervals; `event_catalogue.csv` captures event selection, splits and path hashes; `oracle_references.csv` stores exact references; `manifest.json` preserves source and output SHA-256 hashes. Run `python scripts/run_e22_evidence_check.py` to reconstruct all scenarios and validate each saved score against these original definitions.

## Verified 20-seed, 100-evaluation results

Held-out $J$ mean values:

| Network | GA risk | GA nominal (100 calls) | GA nominal (600 calls) | BPSO risk | Random risk |
|---|---:|---:|---:|---:|---:|
| AARNet | .4967 | .5183 | .5225 | .4955 | .5019 |
| GÉANT | .6739 | .6769 | .7276 | .6552 | .5890 |
| GARR | .6628 | .6543 | .6841 | .6514 | .6180 |

GARR GA risk − random risk = +.0447 (paired bootstrap 95% interval +.0217 to +.0664). GARR GA risk − equal-computation nominal GA = −.0213 (interval −.0335 to −.0099). These are *exploratory within the predeclared simulated event design*, not proof of universal or field robustness. Multiple pair comparisons are uncorrected; only 20 independent seeds contribute sampling variability. Event choices are held fixed.

**Negative result:** risk-aware search did not consistently outperform single-scenario search, and did not outperform the approximately cost-matched nominal GA on any of the three fixed topology/holdout benchmarks. A plausible interpretation is that the larger multi-scenario fitness burden and differences between training and held-out event types matter; this has not been isolated causally.

## Academic integrity

This document is a methods/evidence aid, not a submit-ready coursework report. Develop the assessed discussion, literature integration, and citations in your own words. Do not claim operational IDS efficacy, real fault probabilities, or live field validation.
