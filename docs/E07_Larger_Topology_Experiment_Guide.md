# E07 — Larger real network topologies: experimental guide

> Planning/learning support for COMP1805. Generate and interpret your own assessed results; this file is not assessed report text.

## Dataset provenance and modelling choices

Source topology archive: [Internet Topology Zoo](https://github.com/mroughan/InternetTopologyZoo), published by Knight *et al.* (2011), DOI: https://doi.org/10.1109/JSAC.2011.111002.

| Network | Historical source graph nodes | Unique undirected edges | Original edge records | Transformation |
|---|---:|---:|---:|---|
| AARNet | 19 | 24 | 24 | Original node ID/labels/links as a simple undirected graph |
| GÉANT 2012 | 40 | 61 | 61 | Same |
| GARR 2012 | 61 | 75 | 89 | 14 parallel edge records collapsed to distinct node-pair links |

Original source file and Git blob SHA are recorded in each derived JSON under `data/topologies/`. Connectivity is historical operator topology, **not an observed enterprise attack graph**. Entry points, protected assets, path choices and path weights are explicitly simulated.

## Experimental scenarios fixed *before primary E07 evaluation*

| Network | Simulated entry points | Simulated protected assets | Sensor limit k | Eligible positions | Feasible combinations |
|---|---|---|---:|---:|---:|
| AARNet | Sydney1, Cairns, Perth1 | Hobart, Darwin, Brisbane1 | 3 | 13 | 286 |
| GÉANT 2012 | UK, IS, PT | TR, RU, GR | 2 | 34 | 561 |
| GARR 2012 | Svizzera, Google, CA | LE, PA, AQ | 2 | 55 | 1,485 |

Each of nine source–target pairs contributes up to eight shortest simple paths. The weight normalisation is copied from E01: pairs have equal weight, with within-pair weights decreasing as additional hops increase. **Coverage is the weighted fraction of simulated attack paths intersecting at least one sensor.** No actual intrusion or traffic detection is measured.

### Pilot vs primary runs

A pilot with k = 4/4/5 and 400 evaluations per run is archived in `results/E07_pilot_high_budget`. Greedy placement saturated at 100% on GÉANT/GARR, making those constraints too weak. The sensor budgets were reduced to k = 3/2/2 **before** running the primary 30-seed E07 comparisons. Pilot results are **not** pooled with final results.

## Reproduce E07 on Git Bash (project root)

```bash
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e07_larger_topologies.py --runs 30 --evaluations 40 --output-root results/E07_budget40
python scripts/run_e07_larger_topologies.py --runs 30 --evaluations 100
python scripts/run_e07_larger_topologies.py --runs 30 --evaluations 400 --output-root results/E07_budget400
python scripts/summarize_e07_budgets.py
```

## Experimental fairness

- GA, BPSO and random search have identical objective-call limits of 40, 100, or 400 per run; the initial GA and BPSO population is counted.
- Each configuration has 30 independently seeded runs, seeds 1805–1834, with the same fixed graph, paths and weights.
- Greedy, degree and exhaustive search are separate deterministic baselines, with their own evaluation costs; they are **not** equal-budget algorithms.
- Exhaustive search is feasible for these modest k values and supplies a **verified benchmark optimum** for each topology. Do not assume this remains practical for k=4/5 on larger networks.
- Identical numeric seeds across algorithms do not mean the algorithms receive the same random sample sequence.

## Suggested self-directed analysis

1. Which algorithm has the highest *mean best coverage* under each budget? Which has the lowest variability?
2. Does any metaheuristic beat greedy? If not, is this due to the objective's weighted-maximum-coverage structure?
3. Does the difference between GA and BPSO persist when function evaluations are raised from 40 to 400?
4. Why are all three exact feasible spaces still small enough to enumerate even though the networks have up to 61 nodes?
5. How would evaluation complexity change for k=4 or k=5, and what different data would be needed for realistic deployment costs?
6. What is missing from real-world IDS modelling (sensor capacity, monitoring reach, attacker movement, sensor failure, path probabilities)?
7. Why is weighted path coverage **not** equivalent to attack detection accuracy?

## E07 outputs

- `results/E07_larger_topologies/summary.csv` — primary 100-evaluation comparison.
- `results/E07_budget40/` and `results/E07_budget400/` — independent budget conditions.
- `results/E07_budget_comparison/budget_summary.csv` — aggregated 40/100/400 budget results.
- Three budget sensitivity figures in `results/E07_budget_comparison/`.
- `runs.csv`, `convergence.csv`, `summary.json`, `greedy_trace.csv` for each topology.
- `manifest.json` contains provenance, graph hash, parameters and limitations.
