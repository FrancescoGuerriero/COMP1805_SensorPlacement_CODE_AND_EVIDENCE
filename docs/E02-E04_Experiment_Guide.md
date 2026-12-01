# E02–E04 — Guided baseline experiments (learning reference)

## Scientific question

With two identical sensors and seven eligible locations, how different are random, degree-centrality and greedy placements on the same **simulated** collection of attack paths?

## Fixed experimental conditions

- Network connectivity: Internet Topology Zoo, Abilene historical topology (11 nodes / 14 links).
- Simulated entry/target roles: Seattle and New York; Atlanta and Houston.
- Candidate attack paths: up to six shortest simple paths per entry–target pair; their weights are **assumptions**, not observed attack frequencies.
- Eligible locations: all nodes excluding the entry/target nodes.
- Sensor budget: **exactly two** sensors for comparison (at-most-two is the underlying constraint).
- Fitness: maximize the summed weights of paths traversing at least one sensor.

## Read the source in order

1. `src/sensorplacement/scenario.py`: how paths and weights are formed; `coverage()` function.
2. `src/sensorplacement/baselines.py`: baseline implementations.
3. `scripts/run_baselines.py`: repeatable seeds and reporting.
4. `tests/test_baselines.py`: boundary conditions and verification.

## Baseline logic

- **E02 random placement:** sample exactly two distinct eligible nodes uniformly using an explicit random seed. Repeat 30 times. Report variation.
- **E02 random search comparator:** repeat random sampling *with replacement* for the same count of objective-function evaluations used by greedy; retain the best candidate. This is a different, stronger comparison than a single random draw.
- **E03 degree centrality:** select the two eligible nodes with largest original graph degree. When degrees tie, use deterministic node-ID ordering. Degree ignores simulated path weights.
- **E04 greedy:** begin with no sensors. At each step, score every remaining eligible node added to the current selection. Choose the largest additional path coverage. The final selection uses two sensors.
- **Small exact oracle:** enumerate all `C(7,2)=21` placements and choose the best. Use this only as a verification tool for the small graph, not as a scalable solver.

### Equal objective-function-evaluation design

The greedy method evaluates `m + (m-1) + ... + (m-k+1)` candidates, where `m` is eligible locations and `k` is sensor budget. For Abilene (`m=7`, `k=2`), that is `7+6=13` evaluations. The optional random-search comparator also receives 13 evaluations per run. Centrality and a single random draw each require one final coverage evaluation. The exact oracle evaluates 21 configurations. **Wall-clock time also matters; this evaluation count does not account for graph-degree computation.**

## Mathematical observation for your own interpretation

If path weights are non-negative, adding a sensor cannot *decrease* coverage; a fixed budget of `k` has an optimal solution using `k` nodes. The coverage function is a weighted maximum-coverage objective with diminishing returns: a node contributes less additional coverage when other sensors already cover many of its paths. Consider how this property might influence greedy search.

## Questions to investigate independently

1. Why can a high-degree node have lower *weighted path coverage* than a low-degree node?
2. Why is the best result among 13 random candidates stronger than one randomly selected placement?
3. Does attaining the exact optimum on an 11-node benchmark prove the same method will work equally well on 40–100 nodes?
4. Which differences between the tested methods are due to computational budget rather than algorithm quality?
5. Which modelling assumptions could reverse the ranking (sensor costs, path weights, detection failures, directed reachability)?

## Re-run

```bash
python -m pytest -q
python scripts/run_baselines.py
```

For a quick exploratory configuration:

```bash
python scripts/run_baselines.py --random-runs 10 --seed 42 --budget 3
```

Use results for your own calculations and write your own assessed analysis. No reported coverage is empirical intrusion-detection accuracy.
