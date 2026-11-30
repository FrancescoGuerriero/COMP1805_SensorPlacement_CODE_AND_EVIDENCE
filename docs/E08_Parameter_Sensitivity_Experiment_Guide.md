# E08 — Parameter-sensitivity experiment guide

## Research purpose

Investigate the sensitivity of **Binary PSO** and **Genetic Algorithm** sensor-placement performance to algorithmic parameters, keeping the E07 network topology, attack-path generation rules, weighted-coverage objective, sensor budgets, random seeds, and objective-function evaluation budget fixed.

This is a learning/experiment guide. Interpret the resulting evidence yourself rather than copying the text as assessed report content.

## Experimental matrix

| Group | Method | Parameter being changed | Values | Reference |
|---|---|---|---|---|
| E08-A | BPSO | Inertia weight ω | 0.4, 0.7, 0.9 | 0.7 |
| E08-B | BPSO | Cognitive acceleration c₁ | 1.0, 1.5, 2.0 | 1.5 |
| E08-C | BPSO | Social acceleration c₂ | 1.0, 1.5, 2.0 | 1.5 |
| E08-D | GA | Mutation probability per gene | 0.5/m, 1/m, 2/m | 1/m |
| E08-E | GA | Uniform crossover probability | 0.6, 0.8, 0.95 | 0.8 |
| E08-F | Both | Population/swarm size | 10, 20, 40 | 20 |

Here `m` is the number of eligible sensor locations, not the number of graph nodes.

Each factor is changed independently; all other factors retain E07 values. Defaults: 30 independent seeds, 100 coverage evaluations per algorithm-configuration run. The three E07 topologies are AARNet, GÉANT 2012, and GARR 2012.

**Important:** Reference configurations reused across multiple parameter groups are evaluated only once per topology and seed; the same reference results appear in multiple group summaries for comparison. These are not extra independent observations.

## Mathematical elements to understand

BPSO updates velocity using inertia, personal best and global best:

\[
v_{ij}^{t+1}=\omega v_{ij}^{t}+c_1 r_1(p_{ij}-x_{ij})+c_2 r_2(g_j-x_{ij})
\]

Velocity is transferred into a Bernoulli bit probability using the sigmoid function. Positions are then repaired to contain exactly `k` selected sensors. These repair operations affect the actual search dynamics.

GA generates children through uniform crossover and independent bit-flip mutation. The expected number of flipped genes before cardinality repair is `m × mutation_probability`, so 0.5/m, 1/m and 2/m correspond to about 0.5, 1 and 2 flips per child on average.

At a fixed number of objective calls, increasing population size decreases the number of completed generations/iterations. Therefore a population-size effect is not an isolated population-only mechanism: it also changes the opportunity for iterative updates.

## Run in VS Code (Git Bash)

```bash
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e08_parameter_sensitivity.py
```

For a fast methodological smoke test (not final evidence):

```bash
python scripts/run_e08_parameter_sensitivity.py --topologies Aarnet --runs 3 --evaluations 40 --output-root results/E08_smoke
```

## Outputs

- `runs.csv`: one row per **unique configuration × topology × independent seed**
- `parameter_matrix.csv`: parameter labels, configuration settings, and reference aliases
- `convergence.csv`: best-so-far coverage at each fitness evaluation
- `summary.csv`: mean/SD/median/range and exact-optimum hit counts per parameter level
- `exploratory_best_levels.csv`: the highest sample mean per topology and parameter group; **not a held-out optimality claim**
- `E08-A` … `E08-F` sensitivity figures: parameter values and coverage with SD error bars
- `relative_changes.png`: differences in mean coverage from each algorithm's default
- `manifest.json`: scenario and dataset hashes, experiment settings, limitations, and E07 cross-check

## Evidence interpretation checklist (for your own analysis)

1. Do the best settings agree across all three topologies?
2. Are improvements large compared with run-to-run variability?
3. Does increasing population/swarm size help or reduce iterations under an equal budget?
4. How close is the reference algorithm to the exact optimum and to greedy placement?
5. Could the fixed-sensor repair distort mutation rate or BPSO dynamics?
6. Which settings should be confirmed on **different, previously unused seeds**? Avoid claiming a tuned setting generalises based only on these exploratory runs.
7. If you compare many parameter levels, why should an unadjusted 95% confidence interval not be treated as a definitive statistical test?

## Limitations to document

The Internet Topology Zoo provides historical real topology connectivity, **not observed attacks, vulnerabilities, intrusion detections, or sensor costs**. Attack paths and weights are simulated. Weighted path coverage is not real-world IDS detection accuracy. Population repair changes the raw stochastic operators. Identical seed numbers do not guarantee identical random sequences across changed configurations. Equal objective calls do not equalise wall-clock runtime.
