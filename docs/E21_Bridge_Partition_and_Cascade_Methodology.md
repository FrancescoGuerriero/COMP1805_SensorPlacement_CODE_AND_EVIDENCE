# E21 experimental protocol — failure partitions and cascading link cuts

## Research question

When a fixed topology is physically partitioned, how much of the **original hypothetical security demand** is still reachable, how much of the reachable demand is covered by pre-event sensor placements, and what additional coverage can GA/BPSO achieve by re-optimising after an event under a fixed supplementary evaluation budget?

This extends E20, which excluded bridges and disconnections.

## Topology and security model

- AARNet (19 nodes, 24 unique links), GÉANT 2012 (40, 61), GARR 2012 (61, 75) retain attributed Internet Topology Zoo historical undirected connectivity.
- E07's **hypothetical** three entry points and three protected targets (nine pairs per graph) remain fixed.
- The sensor budget is 3 for AARNet and 2 for GÉANT/GARR. A placement consists of exactly that many distinct eligible node IDs.
- At most 12 shortest simple paths are generated per reachable entry–target pair; within each reachable pair, the same inverse-additional-hop weighting rule is used.

## Why E21 must not renormalise coverage after a partition

Let `P` contain *all original* entry–target demands, with `|P| = 9`, and let `R_e` be the subset still connected after event `e`.

**Reachable demand fraction**:

\[
R(e)=\frac{|R_e|}{|P|}.
\]

**Unconditional monitored original demand** for a sensor placement `S`:

\[
M(S,e)=\frac{1}{|P|}\sum_{(a,t)\in R_e}\sum_{p\in\mathcal P_e(a,t)}q_{p\mid a,t}\,\mathbf1[S\cap p\ne\emptyset],
\qquad \sum_{p\in\mathcal P_e(a,t)}q_{p\mid a,t}=1.
\]

Thus `0 <= M(S,e) <= R(e) <= 1`. **Disconnected pairs contribute zero**. Conditional coverage on reachable demand is `M(S,e) / R(e)` only when `R(e) > 0`. These are different metrics; never present conditional coverage as coverage of original demand. Whole-network component count and largest-component share are also reported; disconnection of an irrelevant leaf can increase component count without disconnecting any of the nine modelled demands.

## Predeclared disruption design

For each topology:

1. **Two single-bridge cuts:** select bridges causing the largest loss of connected entry–target pairs; deterministic lexicographic tie-break. All source-graph nodes remain present.
2. **Two dual-edge cut sets:** consider pairs of original *non-bridge* edges. Each edge alone leaves the whole graph connected, but removal of the pair disconnects it. Rank by lost entry–target demands, then component count, then lexical order.
3. **One three-link cascade:** extend the first two-link cut with a third distinct graph edge, chosen to maximise incremental demand loss and then additional fragmentation.

The candidates are chosen using **graph topology and reachability only**, not optimisation outputs. The stress set is deliberately biased toward disruptive cuts: it is **not** a representative random outage distribution and must not be used for failure-rate/probability estimates. After the first cut, the second/third cut extends the same sequential failure event.

AARNet selected cut reachabilities: single bridges 6/9 each; double cuts 4/9 each; triple 3/9. GÉANT single-bridge cases remain 9/9 (irrelevant leaves), doubles and triple 6/9. GARR bridges and doubles 6/9; triple 3/9.

## Algorithms and evaluation budget

Pre-event GA, BPSO and random-search optimisation: **20 independent seeds** (`82100–82119`), **100 fitness evaluations** per run, population/swarm 20. After each of 15 cuts, each algorithm is **freshly restarted** with a separately derived seed and **another 100 fitness evaluations** on the new connectivity-weighted scenario.

- **Frozen**: keep initial sensors and score their post-event monitored demand; no new optimisation.
- **Restart**: use the new 100-evaluation solution, even if worse.
- **Safeguarded**: keep whichever of frozen or restart has higher event-specific `M(S,e)`; incumbent assessment has an additional single evaluation, and its operational assumption is that the new scenario can be evaluated accurately.
- **Greedy and exhaustive**: event-specific deterministic reference placements; exact counts up to 1,485 candidate placements per graph under its fixed sensor budget. Their evaluation costs are recorded and **not** compared under the GA/BPSO equal-budget claim.

There are 180 distinct pre-event optimiser runs and 900 post-event optimiser runs, hence **108,000 stochastic fitness evaluations**. The safeguard accounts for 900 additional incumbent assessments separately. No measure assumes an optimizer can repair physical connectivity.

## Outputs and checks

- `events.csv`: graph cut edges, sequence-wise connectivity, counts of components, reachability and exact coverage oracle.
- `runs.csv`: placement identities, frozen/restart/safe scores, conditional scores, 100+100 evaluation costs and separate reachable vs unmonitored demand.
- `summary.csv`: 27 topology/event-type/algorithm aggregates, confidence intervals using a **seed-clustered bootstrap** with 1,000 replicates; the 15 selected event cases are fixed.
- `paired_bootstrap.csv`: repeated-seed change in safe/restart coverage, with exploratory intervals.
- `deterministic_references.csv`, `original_references.csv`: greedy/exact search results with evaluation counts.
- `partition_recovery.png`: monitored original demand with the reachable-demand ceiling.
- `manifest.json`: method settings, original source SHA-256 hashes and hashes of six result tables.
- `scripts/run_e21_evidence_check.py`: reconstructs every disruption, routes, weights, connectivity bound, exact oracle, frozen and adapted placement score, CSV source hash and aggregation.

## Interpretation cautions

- E21 measures **hypothetical path visibility**, not IDS classifier recall, traffic-loss probability, attack success or actual network recovery. See E16 for *separate* CIC-IDS2017 flow-classification results.
- Re-optimisation cannot restore disconnected end-to-end paths: when only 3 of 9 pairs remain, 33.33% is the hard upper bound for monitored **original** demand regardless of sensor placement.
- A graph may fragment without affecting the selected entry/target pairs: component count and reachable-pair fraction must be interpreted jointly.
- The disruption set is fixed and impact-ranked; paired confidence intervals capture stochastic optimiser variation **conditional on the same events**, not generalisation to random outages.
- E21 ignores failover links, routing protocols, heterogeneous capacity/latency, propagation of security alerts, real hardware costs, correlated physical hazards and authorised provider deployment.
- The project deadline and academic-integrity instructions take priority over further research extensions. The guide is for understanding and checking results; students must provide their own assessed critical arguments and writing.
