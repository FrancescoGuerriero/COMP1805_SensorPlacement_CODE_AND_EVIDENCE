# E23: Minimax Placement and Hypothetical Event-Weight Sensitivity — Methodological Guide

## Research question
Does switching from mean/tail risk optimisation (E22) to **strict worst-case (maximin) optimisation**, or changing assumed disruption probabilities, improve *held-out* simulated sensor-placement coverage when fitness computation is costed fairly?

## Reused experimental universe
- Historical network connectivity: AARNet (19 nodes), GÉANT 2012 (40), GARR 2012 (61); two/three chosen sensors per E07 scenario rules.
- Original baseline security endpoints, demand, paths and normalized coverage: **simulated**, not measured attacks.
- Training: 6 E22 scenarios = nominal, 3 high-usage link failures, 2 single-bridge failures.
- Held-out scoring: 8 E22 scenarios = 3 uniform link failures, 2 hypothetical route shifts, 2 two-link cuts and 1 three-link cascade.
- Full repetition: 15 seeds per method/topology, 100 candidate evaluations for multi-scenario searches, population/swarm 20.

**Caveat:** Hold-out events were excluded from *algorithmic fitness*, but have already been examined at the study-design level during E22. These are new-to-the-algorithm events, **not** an independent unseen external validation sample.

## Formulation

For a selected sensor set \(S\), scenario \(j\), let

\[c_j(S)=\sum_{p\in P_j} w_p\,\mathbb{1}[S\cap p\ne\varnothing]\]

where paths and weights are hypothetical, and disconnected entry-to-target demand remains unmonitored rather than being renormalised to connected demand.

**Worst case:**

\[\max_{S:\,|S|=k}\;\min_{j=1}^{6}c_j(S).\]

**Probability-weighted expected score under analyst assumptions \(\pi\):**

\[\max_{S:\,|S|=k}\;\sum_{j=1}^{6}\pi_jc_j(S),\qquad \pi_j\geq 0,\quad\sum_j\pi_j=1.\]

These \(\pi_j\) values are **hypothetical scenario frequencies**, not inferred failure rates. In addition to uniform weights, training scenarios receive a 5x weight multiplier for the bridge-focused regime, a 4x multiplier for high-usage failure events, or an 8x multiplier for the nominal-focus diagnostic; all weights are normalised. Hold-out sensitivity uses uniform weights, 6x route-shift emphasis, and 6x partition/cascade emphasis, respectively. Weight selection uses event **category only**, never classifier outputs or chosen sensor placements.

## Methods and fair computational comparison

- GA minimax; BPSO minimax; random minimax.
- GA and BPSO uniformly weighted coverage.
- GA with bridge-focused weighting and with high-usage-focused weighting.
- GA nominal-only, **cost matched** at 600 candidate evaluations.
- All risk methods: 100 fitness evaluations × 6 simulated scenarios = **600 raw coverage calculations** per stochastic run.
- Nominal GA control: 600 candidates × 1 scenario = **600 raw calculations**.
- Exact enumeration of all \({m\choose k}\) feasible placements per topology validates the **training optimum** of all risk objectives (286, 561 and 1,485 placements, respectively). These oracle computations are not part of the 600-call stochastic search budget.

The 360 stochastic runs use **216,000 raw scenario coverage calls** in total. Exact enumeration is separately disclosed and not conflated with heuristic budgets.

## Observed findings (15 runs, raw summary tables verified)

| Method | AARNet held-out worst | GÉANT held-out worst | GARR held-out worst |
|---|---:|---:|---:|
| GA minimax | 23.60% | 53.30% | 27.39% |
| BPSO minimax | 24.37% | 52.14% | 27.99% |
| Random minimax | 23.06% | 46.82% | 28.96% |
| GA expected/uniform | 20.79% | 53.22% | 27.58% |
| GA nominal cost-matched | 20.87% | 57.70% | 29.52% |

AARNet: minimax GA beats uniform-probability GA by **2.81 percentage points in worst-case coverage**, but reduces average held-out coverage by **7.22 points**. GÉANT and GARR: nominal GA with the same raw scenario-evaluation count wins the worst-case comparison in this experiment. There is **no general evidence of minimax superiority**. Risk-prior changes have network-specific effects. **Random minimax** is slightly stronger in mean worst-case score than GA minimax on GARR, another reason not to cherry-pick.

The paired intervals in `paired_bootstrap.csv` are exploratory and unadjusted for multiple comparisons. Identical seeds pair stochastic runs; the disruption set stays fixed. Outcomes are percentages of simulated original demand rather than real IDS precision or recall.

## Evidence verification

`python scripts/run_e23_evidence_check.py` reproduces each assumed probability from event categories, verifies original topology hashes and scenario path digests, recomputes all recorded coverage scores, checks feasibility, raw evaluation budgets, exact training optima, per-method sample statistics and confidence-interval effect means. It fails on tampered output hashes.

Key files: `runs.csv` (full per-seed placements and scores), `summary.csv`, `assumed_probabilities.csv`, `event_catalogue.csv`, `exact_training_references.csv`, `paired_bootstrap.csv`, `probability_sensitivity.png`, `manifest.json`.

## Suggested independent critical evaluation questions

1. Why can maximin choose a different placement from maximum mean coverage, and when is such conservatism valuable?
2. Are the assumed event weights justifiable in a real deployment without empirical failure-rate data?
3. Why does cost-matched nominal optimisation compete effectively with scenario-aware optimisation?
4. What is the methodological consequence of reusing E22's hold-out event definitions and historical topology graphs?
5. Would real deployment costs, correlated outages, sensor reliability or independently sourced traffic routes alter the model's conclusions?

**Not a production IDS evaluation.** The experiment measures simulated coverage of hypothesised routes on historical connectivity graphs. E16 classification and localhost telemetry are distinct, non-field experiments.
