# E06 — Genetic Algorithm sensor-placement experiment guide

**Learning-support material for COMP1805.** Use the code and figures to verify the
method and conduct your own academic analysis; do not copy generated
interpretation into assessed submissions.

## Research focus

The optimisation problem is fixed-cardinality **weighted maximum coverage**:
select exactly `k` eligible network nodes to maximise the sum of simulated
attack-path weights intercepted by at least one deployed sensor.

- The **historical graph connectivity** comes from Internet Topology Zoo.
- Entry points, protected assets, enumerated paths, and importance weights are
  **simulation assumptions**, not recorded attacks.
- Coverage indicates a path crossing a sensor location, **not** a measured IDS
  detection rate or attack prevention probability.

## Representation and GA operators

A chromosome `x` has one bit for each eligible location:
`x_j = 1` means a sensor is deployed at node `j`.

The current feasibility rule is **exactly k** selected locations, motivated by
nonnegative path weights and a fixed sensor budget.

Each generation:

1. Scores initial feasible population using `scenario.coverage`.
2. Retains the best `elite_count` chromosomes as **cached, not re-evaluated** survivors.
3. Selects parents using tournament selection.
4. With crossover probability `p_c`, builds a child via uniform crossover.
5. Independently flips each gene with bit-mutation probability `p_m`.
6. Repairs the resulting chromosome to exactly `k` sensors by uniformly
   removing selected bits or adding unselected bits as necessary.
7. Evaluates the feasible child's weighted path coverage.
8. Records best-so-far coverage after **every objective evaluation**.

The repair operator changes the sampling distribution of the raw genetic
operators. It is therefore an explicit design decision and a limitation.

**Default GA:** population 20, 400 direct coverage evaluations, crossover 0.8,
mutation 1 / number of eligible nodes, tournament 3, elites 2. These defaults
are a reference, not a proven optimum.

## Fair experimental comparison

Run all stochastic methods with the **same**:

- Topology and simulation scenario
- Sensor budget `k`
- Weighted coverage objective
- Number of actual objective evaluations per run (including initial population)
- Explicit list of 30 integer seed labels

Note: the same integer seed across different optimisers does not produce the
same random-number stream or identical random candidates. Greedy and exhaustive
search report their own evaluation counts, which differ from the stochastic
budget and must not be described as equal-budget comparisons.

## Commands (Git Bash, Windows VS Code)

```bash
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_ga.py --runs 30 --population-size 20 --swarm-size 20 --evaluations 400
python scripts/run_e06_budget_sweep.py --runs 30 --population-size 8 --swarm-size 8 --evaluation-budgets 8 13 20 40 100 400
```

### Output locations

`results/E06_ga/`

- `runs.csv`: GA, BPSO and equal-budget random search for each seed, including
  solution, weighted coverage, runtime and objective evaluations
- `convergence_all_runs.csv`: best-so-far GA/BPSO values per fitness evaluation
- `summary.json`: fixed scenario, SHA-256, parameter configuration, summaries,
  limits, and exact optimum where computable
- `convergence_comparison.png`: mean GA and BPSO convergence
- `final_coverage_boxplot.png`: final-score distributions (may collapse to a line)
- `best_ga_placement.png`: example best GA placement
- `budget_sweep_runs.csv`, `budget_sweep_summary.csv`: tight-budget comparison
- `budget_sweep_manifest.json`, `budget_sweep.png`: settings and plot

## How to interpret Abilene

The fixed Abilene scenario has **7 eligible nodes** and **k = 2** sensors. There
are only `C(7,2) = 21` distinct feasible placements. An exhaustive oracle
checks all 21. The greedy heuristic reaches the optimum with 13 objective
calls. Therefore, comparing stochastic algorithms at 400 calls **saturates a
tiny feasible search space**: the three stochastic methods all reach the exact
70.3772% optimum in all 30 default-seed runs. This outcome does **not** show
that GA or BPSO is better than random search or greedy.

In the supplementary evaluation-budget sweep (population size 8 for both GA
and BPSO), the mean best coverage (%) for 30 runs is:

| Calls | GA | BPSO | Random |
|---:|---:|---:|---:|
| 8 | 68.3839 | 68.3839 | 68.3839 |
| 13 | 68.6772 | 68.7365 | 69.6540 |
| 20 | 69.4475 | 69.3953 | 69.8927 |
| 40 | 69.9760 | 69.8892 | 70.1825 |
| 100 | 70.3772 | 70.2822 | 70.3285 |
| 400 | 70.3772 | 70.3772 | 70.3772 |

These are **observations from this one simulated scenario**, not general
performance claims. A claim of algorithmic superiority would require
more challenging graphs, repeated runs, uncertainty summaries, and careful
inspection of parameter selection/testing separation.

## Good questions for your own critical discussion

1. Why do 400 calls oversample a 21-combination search space?
2. Why does greedy selection use fewer evaluations, and what properties of
   weighted path coverage make greedy a strong comparator?
3. Does the GA's fixed-k repair change exploration and exploitation?
4. What differs between GA crossover/mutation and BPSO velocity updates?
5. Do results change on a graph with hundreds or thousands of feasible sensor
   placements, especially with a tight evaluation budget?
6. What does the objective **not** capture: sensor cost heterogeneity,
   detection probability, undetectable attacks, operational constraints, or
   deliberate adversarial evasion?

## Next appropriate experiment

E07 should use an independently sourced larger network topology or a clearly
labelled synthetic graph, with documented entry and asset assumptions.
Select the scenario specification **before** examining its final benchmark
scores. Keep the weighted coverage formulation and budget accounting
unchanged for the primary comparison. A second analysis can explore
parameter sensitivity and robustness to a failed sensor.
