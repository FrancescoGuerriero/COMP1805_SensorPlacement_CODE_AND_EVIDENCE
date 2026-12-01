# E24 — Distributionally Robust Cybersecurity Sensor Placement

## Objective and status

Extends E23 without changing the E01–E23 evidence. Each fixed-cardinality sensor placement is assessed on six **simulated** training disruption scenarios. E24 does not infer real failure probabilities or test operational physical deployments.

The **distributionally robust** objective is

\[
\max_{S \subseteq V_{eligible}, |S|=k}\ \min_{p\in\mathcal U_\rho(p_0)}\sum_{j=1}^{6}p_j C_j(S),
\qquad \mathcal U_\rho(p_0)=\{p\geq0,\sum_jp_j=1,\|p-p_0\|_1\leq\rho\}.
\]

`C_j(S)` is original-demand-weighted attack-path coverage on scenario `j`. The L1 radius controls how much hypothetical event probability mass can be shifted. Radius **0** is nominal weighted expectation; radius **2** is equivalent to minimax over the six observed training scenario types. Intermediate radii interpolate between the two. A simple mass-transfer routine computes the inner minimisation exactly; an independent SciPy LP oracle validates it on random examples in the test suite.

## Declared study design

- **Graphs:** Internet Topology Zoo derived AARNet, GÉANT 2012 and GARR 2012 (see `ATTRIBUTION.md`). Connectivity is historical; the attack paths, endpoint roles and disruptions are synthetic.
- **Train:** E22's six predeclared scenarios (one nominal, three high-usage link cuts and two bridge cuts).
- **Hold-out:** E22's eight different scenarios (three uniform link cuts, two route changes, two dual cuts and one cascade). Their scores do **not** enter candidate evaluation or the algorithm's training objective.
- **Centres:** uniform or bridge-focused assumed probability vectors, not estimated probabilities.
- **L1 radii:** 0, 0.5, 1, 2 (uniform) and 1 (bridge-focused).
- **Methods:** GA at each of the five parameterisations, BPSO and random search at uniform radius 1, and equal-raw-scenario-cost nominal GA/BPSO.
- **Stochastic replications:** 15 seeds (92400–92414) per method/network; 100 robust fitness evaluations per run, population/swarm size 20.
- **Raw cost accounting:** Each multi-scenario fitness call evaluates six scenario coverages; controls consume 600 nominal fitness calls. Thus each method/run consumes **600 raw scenario-coverage calls**. LP/mass-transfer overhead, model construction, and offline exact-search work are not equated by this budget.
- **Exact reference:** enumerate all legal placements on each graph and score each placement under the five training objectives. Exact searches are an offline benchmark, not part of the stochastic budget.
- **Summary statistics:** mean and standard deviation of held-out worst-event coverage, held-out uniform-average and two alternative held-out weightings; paired-seed bootstrap intervals (1,000 resamples, uncorrected for multiplicity).

## Main results (held-out worst single-event coverage, %)

| Method | AARNet | GÉANT | GARR |
|---|---:|---:|---:|
| GA uniform L1=0 | 20.79 | 49.63 | 27.70 |
| GA uniform L1=0.5 | 21.18 | 50.42 | 29.03 |
| GA uniform L1=1.0 | 21.89 | 47.90 | 28.18 |
| GA uniform L1=2.0 | 24.56 | 49.26 | 24.90 |
| GA bridge-centred L1=1.0 | 24.37 | 51.32 | 23.60 |
| BPSO uniform L1=1.0 | 21.49 | 49.43 | 26.81 |
| Random uniform L1=1.0 | 21.49 | 42.14 | 28.68 |
| GA nominal, cost-matched | 20.87 | 56.70 | 29.52 |
| BPSO nominal, cost-matched | 20.87 | 57.70 | 29.52 |

**Caution:** A radius optimised to protect the six training scenarios is *not a mathematical worst-case guarantee* for the eight distinct held-out scenario types. The hold-out comparison is empirical **within a simulator**, conditional on selected network graphs and event construction rules.

## Illustrative contrasts

- AARNet: radius 1 vs radius 0 changes held-out worst-event coverage by **+1.10 percentage points**, but average held-out coverage by **−7.32 points**. The exploratory bootstrap interval on the minimum difference is **+0.52 to +1.72** points.
- GÉANT: the cost-matched nominal GA obtains **56.70%** worst-event coverage, versus **47.90%** for radius-1 GA. This reinforces E22/E23's cost-normalisation warning.
- GARR: radius 1 improves on radius 2 by **+3.29 points** for worst-event coverage, but the comparison is conditional on these events and seeds.

The experiment tests algorithm behaviour and modelling assumptions, not physical security assurances. No result proves a universally optimal uncertainty radius, or operational IDS detection capability.

## Reproduce and audit

```bash
python scripts/run_e24_distributionally_robust.py --runs 15 --evaluations 100 --population-size 20 --paths-per-pair 12 --seed-start 92400 --event-seed 72200 --bootstrap 1000
python scripts/run_e24_evidence_check.py
python -m pytest -q
```

Evidence in `results/E24_distributionally_robust/`:

- `runs.csv` — every selected placement, candidate budget, raw coverage-call count and held-out scores
- `summary.csv` — repeated-run aggregate statistics
- `training_oracle.csv` — exact objective optima (not paid out of heuristic budget)
- `event_catalogue.csv` and `assumed_probabilities.csv` — scenario hashes and hypothetical centre distributions
- `paired_bootstrap.csv` — exploratory paired-seed differences
- `distributional_sensitivity.png` — mean held-out average and worst-event coverage
- `manifest.json` — all parameters, source hashes and output checksums

### Questions for independently written critical analysis

1. Under which assumptions is minimax preferable to an expected-value criterion?
2. Why is a held-out worst event *not* covered by the training uncertainty set's guarantee?
3. Which experiments would test robustness against missing or badly calibrated event types?
4. How does matching raw scenario coverage calls differ from matching CPU time or energy?
5. How can the zero/low-rate IDS alerts of E13–E16 prevent interpreting coverage as attack detection?
