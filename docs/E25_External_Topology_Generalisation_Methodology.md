# E25 — new-topology and new-disruption validation

## Research question

Does the predeclared E24 robust-placement *procedure* generalise when applied to three historical topology graphs that were not used in E22–E24, and to eight previously unused synthetic failure/demand conditions per graph?

## Source provenance

The three undirected graph extracts were transcribed from the Internet Topology Zoo GitHub GML files and contain only nodes/labels and edges. Their upstream Git **blob SHA values** are preserved in each derived JSON:

- **Nsfnet**: `40686c419bb701e36709c91b71e35d3fa4bc47be`, 13 nodes / 15 links
- **Canerie**: `22610294be2b28b0d699697d5159a81ac134e95f`, 32 nodes / 40 links
- **Janetbackbone**: `cb7e0c2f636e81a431d4ab9022fbf7c5`, 29 nodes / 45 links

Upstream: `https://github.com/mroughan/InternetTopologyZoo/tree/main/gml`. The GitHub file API was consulted to confirm these blob identifiers. Historical carrier topology is **not** a contemporary operational network measurement. CANARIE additionally includes external connectivity/peering nodes and one originally planned edge; these were retained as depicted in the source and must not be interpreted as deployed sensors.

## Design

- Three explicitly hypothetical entry IDs and three target IDs are chosen for each network. CANARIE endpoints were selected for geographic/topological spread during exploratory design, **before the final 15-seed run**, but not as a blind external benchmark. Two sensors; entry and target sites ineligible.
- At most twelve shortest simple candidate paths per pair, with inverse-extra-hop weight and equal original pair importance.
- One deterministic seeded scenario generator per topology: **six development conditions** (nominal; four link failures; one source-target demand mix change), **eight holdout conditions** (six different single/multi-link outages; two new demand-mix changes). Repeated path distributions are rejected *without inspecting optimiser performance*.
- Disconnected source-target demands are retained in the original denominator, with zero coverage. Some holdout conditions may cut a graph into components.
- GA expected coverage, GA worst expected coverage over an L1-radius-one probability ball, BPSO robust, random robust and nominal GA evaluated with equivalent primitive coverage-call budgets.
- Each robust candidate scores six development scenarios: 100 candidates × 6 = 600 primitive scenario calculations. Nominal GA uses 600 candidates scored once. Offline oracle enumeration and holdout calculations are **separate** and not charged to optimiser budgets.
- **15 seeds per method × 5 methods × 3 networks = 225 runs; 135,000 primitive optimisation-scenario calls.** Exact enumeration on 21, 325 and 253 feasible placements supplies three training objectives per network.
- Heldout score is the fraction of original modelled demand covered (minimum, arithmetic mean, bottom quartile and worst-distribution expectation). These are not IDS true-positive rates.
- 1,000-replicate paired seeded bootstrap differences are exploratory, with no correction for multiple comparisons.

## Reproduction

```bash
python scripts/_prepare_e25_topologies.py
python scripts/run_e25_ood_validation.py --runs 15 --evaluations 100 --population-size 20 --paths-per-pair 12 --seed-start 92500 --event-seed 72500 --bootstrap 1000
python scripts/run_e25_evidence_check.py
python scripts/run_e25_report_figures.py
python -m pytest -q
```

## Interpretation and limitations

The robust GA does not consistently outperform cost-matched nominal GA; it ties on NSFNET but underperforms on CANARIE and JANET under heldout worst-case coverage. The final holdout was not used in the optimisation score, but the topologies, threat endpoints and synthetic generator are analyst-selected. This is **protocol portability**, not direct cross-topology transfer learning of placement coordinates. No actual carrier failures, sensor purchases or physical deployments are observed. Exact best placements are used to audit training objective feasibility, not to select a test-winning method.
