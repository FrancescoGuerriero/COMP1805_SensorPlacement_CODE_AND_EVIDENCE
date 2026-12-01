# E01 — Topology and simulated sensor-placement scenario

## Source and goal

E01 builds the **problem instance**, not an optimisation result. The graph is based on the historic Abilene connectivity extract credited to the Internet Topology Zoo / Knight et al. (2011). The original project provenance and node/link SHA-256 are recorded in `../results/E01/scenario.json`; the graph is stored in `../data/topologies/Abilene_derived.json`.

- **Historical connectivity:** 11 nodes and 14 undirected links.
- **Hypothetical entry nodes:** Seattle and New York.
- **Protected target nodes:** Atlanta and Houston.
- **Eligible placements:** Chicago, Indianapolis, Washington DC, Sunnyvale, Los Angeles, Denver and Kansas City.
- **Sensor budget:** exactly two nodes, excluding entries and targets.
- **Candidate paths:** the first six shortest simple paths per entry–target pair, 23 paths in the stored scenario.
- **Path weights:** equal importance per entry–target pair, with inverse extra-hop weighting within each pair; weights sum to one.

For sensor set \(S\) and simulated candidate paths \(P\), the original weighted-coverage objective is

\[ C(S) = \sum_{p\in P} w_p \mathbf{1}[V(p)\cap S\ne \varnothing]. \]

The `example_sensors` in `scenario.json` are a demonstration; their reported coverage is **54.9947%**, not an optimality claim. No actual attacks, captured flows, packet traces or operational sensor observations were used in E01.

## Reproduce

```bash
python scripts/run_e01.py
```

Inspect `results/E01/scenario.json`, `results/E01/paths.csv` and `results/E01/topology.png`. For optimisation, continue with [E02–E04](E02-E04_Experiment_Guide.md), [E05](E05_BPSO_Experiment_Guide.md) and [E06](E06_Genetic_Algorithm_Experiment_Guide.md).
