# E05 — Binary PSO for sensor placement (educational implementation guide)

## Research problem

Select exactly *k* eligible sensor sites on a fixed topology, maximising the sum of hypothetical path weights intercepted by at least one sensor. This uses the original E01 attack-path scenario and `scenario.coverage()` without modification.

- **Observed data:** Abilene graph connectivity from Internet Topology Zoo.
- **Simulated data:** entry points, protected assets, sampled attack paths, path weights.
- **Meaning of coverage:** a model of placement opportunity, **not** measured intrusion-detection accuracy.

## Encoding and algorithm

A particle position is a binary vector `x` of length `m` (eligible monitoring nodes). A 1 deploys a sensor at that node, and the sum of bits must equal the sensor budget `k`.

For particle *i*, dimension *j*, and iteration *t*, the standard binary PSO-inspired velocity update is:

\[
v_{ij}^{t+1} = \omega v_{ij}^{t} + c_1r_1(p_{ij}-x_{ij}^{t}) + c_2r_2(g_j-x_{ij}^{t}),
\]

where `p` is personal best, `g` is global best, and the two random draws are uniform on [0,1]. Velocities are clipped to `[-vmax,vmax]`, mapped through `sigmoid(v)`, and used as independent probabilities to draw proposed bits.

**Constraint handling:** sigmoid-sampled vectors need not select exactly `k` sites. Repair keeps the highest-probability selected bits when there are too many, or adds the highest-probability unselected bits when there are too few (seeded random ties). This changes the raw BPSO proposal distribution and should be discussed as an implementation choice, not attributed directly to the original BPSO.

**Objective:** maximise `scenario.coverage(scenario, sensors)`, the weighted share of simulated paths intercepted by at least one chosen site.

## Evaluation-budget accounting

One direct call to `coverage()` is one fitness evaluation, even if a position repeats. Initial population evaluations count. E05 main configuration uses 20 particles and 400 evaluations per run. That means the initial 20 candidates plus 19 complete update rounds = 400 evaluations. Nonmultiples of swarm size use a partial final update round and still stop at the exact evaluation budget.

- For **BPSO vs random** at 400, both get exactly 400 objective evaluations per run, with seeds `1805` ... `1834`.
- Greedy requires 13 evaluations, degree centrality 1, and exact enumeration 21. Comparing those methods requires reporting the unequal search costs.
- The initial Abilene setting has only `C(7,2)=21` possible feasible placements, so 400 evaluations can saturate the search space and obscure algorithm differences.

## Inspect or repeat

```bash
python -m pytest -q
python scripts/run_bpso.py --runs 30 --swarm-size 20 --evaluations 400 --seed 1805
python scripts/run_e05_budget_sweep.py --runs 30 --swarm-size 8 --evaluation-budgets 8 13 20 40 100 400
```

The smaller-budget pilot uses **swarm size 8** throughout so the smallest evaluation budget is feasible. It differs from the main reference swarm size 20; do not conflate these as a one-variable sensitivity experiment. The random search independently draws feasible `k`-element subsets with replacement between candidates. Its seed integer matches BPSO's but its internal random sequence differs after initialisation.

## Outputs

- `runs.csv`: one row per seed, coverage, sensor locations, exact gap, runtime, evaluation count.
- `convergence_all_runs.csv`: per-evaluation best-so-far coverage, raw candidate coverage and sensor count.
- `summary.json`: full input topology digest, hyperparameters, assumptions, baselines, summary statistics.
- `convergence.png`: mean BPSO best-so-far + sample-SD shading (30 runs).
- `distribution.png`: final coverage distribution against equal-budget random search.
- `best_placement.png`: example best sensor positions.
- `budget_sweep_runs.csv`, `budget_sweep_summary.csv`, `budget_sweep.png`: limited-budget comparison.

## Questions for the student's own critical analysis

1. Why is the exact best coverage less than 100% with two sensors?
2. Why can a best-of-400 random search match the optimum on a 21-combination space?
3. Why can BPSO underperform random search at low budgets? Consider swarm initialization, repair, and velocity dynamics.
4. Does a 30/30 exact-optimum success rate tell us anything about performance on larger graphs with many feasible configurations?
5. Why is comparing 400-evaluation BPSO with 13-evaluation greedy not a fair budget-matched test?
6. How could changing the weighting model or permitting sensor failures change the optimum?

The report's interpretations, calculations and final assessed content must be written and independently checked by the student under the COMP1805 AI-use conditions.
