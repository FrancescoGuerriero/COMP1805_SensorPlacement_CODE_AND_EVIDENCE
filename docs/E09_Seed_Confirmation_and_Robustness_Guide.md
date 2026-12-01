# E09 — Independent-Seed Confirmation and Single-Sensor Failure

**Purpose.** Confirm whether parameter trends chosen from E08 persist on random seeds not used for parameter selection, then quantify resilience of each selected deployment when exactly one sensor is unavailable. This is an experimental learning guide, not assessed report text.

## What remains unchanged

- Historical connectivity: Internet Topology Zoo derived AARNet, GÉANT 2012 and GARR 2012 graphs; source and transformations documented in `ATTRIBUTION.md`.
- Simulated sources, targets, path sets, and hypothetical path weights from E07/E08. No attack labels, real vulnerabilities, or observed IDS events are available.
- Primary objective: maximise weighted fraction of modelled attack paths intersected by at least one deployed sensor, with exactly `k` eligible sensor locations.
- Objective-function evaluation budget: **100** per stochastic algorithm and run, including initial populations and repeated candidate evaluations.
- 30 confirmation seeds `81805`–`81834`, disjoint from E08 exploratory seeds `1805`–`1834`.

## E08 parameters frozen before confirmation

| Network | GA reference | GA challenger | BPSO reference | BPSO challenger |
|---|---|---|---|---|
| AARNet | crossover 0.80 | crossover 0.95 | inertia 0.70, swarm 20 | none: reference already best in E08 |
| GÉANT | crossover 0.80 | crossover 0.95 | inertia 0.70, swarm 20 | none: reference already best in E08 |
| GARR | crossover 0.80 | crossover 0.95 | inertia 0.70, swarm 20 | swarm 40, other settings unchanged |

GA baseline and crossover challenger each use population 20 and the original default `1/m` mutation probability. All methods use the same 100 objective evaluations, but this does not equalise wall-clock time. Only one experimental parameter is changed per selected challenger.

## The robustness measure is different from the fitness function

Let `S` denote a placement with exactly `k` sensors and `C(S)` its simulated weighted path coverage. For a failure of sensor `s`:

\[
C_{-s}(S) = C(S \setminus \{s\}).
\]

The **worst-case one-sensor-failure coverage** is:

\[
R_{\mathrm{worst}}(S)=\min_{s\in S} C(S\setminus\{s\}).
\]

The **mean one-sensor-failure coverage** is:

\[
R_{\mathrm{mean}}(S)=\frac{1}{|S|}\sum_{s\in S}C(S\setminus\{s\}).
\]

The **worst-case coverage loss**, in percentage points, is:

\[
100\,[C(S)-R_{\mathrm{worst}}(S)].
\]

These are **post-hoc measurements**: GA, BPSO, and random search still select sensors solely to optimise nominal `C(S)`. No sensor is replaced after failure. Path distributions and weights do not change as the failure occurs.

## Deterministic references

For all three small/medium networks the project computes exact nominal coverage by evaluating every feasible `k`-subset. E09 also exhaustively evaluates each subset against the *different robustness objective* `R_worst`. This second oracle is a reference for the resilience trade-off, not a 100-evaluation competitor. Greedy and degree-centrality placements are also evaluated under both objectives. Separate objective-call counts are disclosed in `manifest.json`.

## Study questions

1. Did increasing GA crossover from 0.80 to 0.95 help under unseen random seeds on every topology? Quantify paired mean changes and uncertainty.
2. How do nominally strong placements perform when one sensor disappears? Is the drop related to topology or `k`?
3. Does the **normal-coverage-optimal** placement also maximise worst-case one-failure coverage? Compare GARR's exact reference solutions.
4. Is the BPSO swarm-size-40 result on GARR consistent with E08, or was the exploratory improvement seed-dependent?
5. Does the greedy method's strong nominal performance necessarily imply resilience? Why might it not?
6. Why does a fixed path set fail to capture adaptive intruders, real-world monitoring capability, placement costs, sensor failure probabilities and actual detection accuracy?
7. Why are uncorrected bootstrap confidence intervals across multiple exploratory comparisons not proof of significance?

## Output files

- `runs.csv`: raw per-seed nominal and robustness metrics, sensors and actual evaluated budget.
- `failure_events.csv`: every hypothetical single-sensor failure and coverage after removal.
- `summary.csv`: mean, sample SD and exact-optimum hit counts per topology/method.
- `paired_bootstrap.csv`: paired mean percentage-point changes and deterministic percentile-bootstrap 95% intervals (exploratory, uncorrected).
- `deterministic_references.csv`: greedy, degree, exact nominal and exact robust configurations.
- `manifest.json`: seed schedule, fixed E08 choices, per-network topology hashes, objective-call accounting and modelling limitations.
- `nominal_coverage.png`, `worst_failure_coverage.png`, `coverage_robustness_tradeoff.png`.

## Rerun using VS Code Git Bash

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e09_seed_robustness.py --runs 30 --evaluations 100
```

Fast smoke test (not complete research evidence):

```bash
python scripts/run_e09_seed_robustness.py --topologies Aarnet --runs 3 \
  --evaluations 40 --bootstrap-replicates 100 --output-root results/E09_smoke
```

**Academic integrity:** verify and interpret your own results; use these files as learning, planning and experiment-support material, not as automatically generated assessed analysis.
