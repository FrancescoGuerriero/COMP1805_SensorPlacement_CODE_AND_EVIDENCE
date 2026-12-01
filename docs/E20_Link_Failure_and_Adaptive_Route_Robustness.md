# E20 — Topology Link Failure and Adaptive Attack-Route Robustness

## Research objective

Test whether fixed GA/BPSO placements remain effective when a graph link becomes unavailable or hypothetical attacker routing preferences change, and quantify the **extra objective-evaluation cost** of fresh post-event reoptimisation. This is an extension of the E07/E15 *nominal weighted coverage* formulation; it does not assert observed cyberattacks, packet-based network emulation, or live service-provider access.

## Source and modelling boundary

- Network nodes and undirected links: the previously attributed, derived Internet Topology Zoo AARNet, GÉANT 2012, and GARR 2012 graphs. GraphML-to-simple-graph transformations were documented previously.
- Entry points, high-value targets, attack routes, path weights, sensor locations, node visibility rules, network outages, adversarial route changes: **hypothetical**.
- Baseline security roles: exactly those in E07 (`run_e07_larger_topologies.SCENARIOS`). Initial sensor counts: AARNet 3, GÉANT 2, GARR 2.
- Each entry-to-target pair has equal total hypothetical weight. Candidate paths within a pair receive a normalized inverse-additional-hop weight. **Scores are normalized anew on each disrupted scenario.** A post-event percentage is therefore a value under a changed model, not a directly measured service-availability percentage or a guaranteed comparable probability.

## Predeclared disruption design

For each topology, construct a baseline scenario with the first 12 shortest simple paths per pair. Determine all non-bridge edges. Choose:

1. Three edges with highest *pre-event simulated path-weight usage* among non-bridge links (deterministic tie break by node ID). These are **targeted stress tests**, not representative random faults.
2. Three additional, non-overlapping non-bridge edges sampled uniformly without replacement using recorded seeds. These are a small illustrative sample, not a population estimate of outage frequencies.
3. Two hypothetical route shifts, choosing candidate paths after skipping the first 1 or 3 shortest simple paths per pair. Where insufficient alternatives exist, the code falls back to available shortest routes and records the number of such source-target pairs. These are preference changes, **not graph link failures**.

Total: 8 disruptions per graph, 24 overall. Bridge failures and disconnected topologies are deliberately excluded: this experiment does not establish resilience to partitions, cascades or network-wide service loss. The event-set path and source-data SHA-256 hashes are recorded.

## Equal-budget optimisation and adaptive policy

- 20 independent initial seeds per network and algorithm, initial objective budget **100** per run.
- Algorithms: existing E06 GA, E05 BPSO and best-of-100 uniform random placement. The E07 greedy method is an additional deterministic benchmark, reported with its own evaluation count.
- Freeze initial sensor selection and **score it on each post-event scenario**. This incurs no *post-event optimisation*, but scoring the incumbent still invokes the coverage function once.
- Independently **restart** each search algorithm after learning the disrupted scenario with **100 more objective evaluations**. This is not an equal-*total-cost* comparison against freezing, and not warm-start or online learning.
- Safeguarded adoption evaluates both the incumbent and the restarted candidate on the same post-event objective, then selects the better one (tie retains incumbent). This requires the extra 100 restart evaluations **plus one post-event incumbent assessment**. Thus the safeguard cannot reduce modelled coverage, but it relies on the assumed disrupted scenario being known accurately.
- Exact post-event enumeration is calculated separately for each event (AARNet: 286, GÉANT: 561, GARR: 1,485 placements per event). The oracle does not have the same computational budget. Greedy also has its separately recorded candidate-evaluation cost.

Metrics: pre-event placement coverage, post-event frozen coverage, fresh restart coverage, safeguarded post-event coverage, proportion of proposed placements adopted, post-event oracle coverage/gap, and computational costs.

## Statistics and boundaries

Within each topology/event type/method, results are averaged across the fixed disruption set and 20 seeds. Bootstrap confidence intervals on **same-seed paired gains**, averaging repeated events *within each seed before resampling*, preserve seed-level clustering. They are exploratory 95% intervals **conditional on this fixed set of simulated events**; they do not support claims about the global distribution of future outages. No multiplicity correction is applied.

A fresh restart can be worse than leaving deployed sensors untouched; **never infer universal adaptation benefit from only the positive mean rows**. The safeguarded policy prevents this specific modelled regression by comparing both candidates, but does not guarantee any operational improvement. For real deployment, sensor reconfiguration downtime, monetary cost, traffic rerouting protocols, link failure frequencies, and current attack telemetry would need measurement.

## Reproduction — Windows VS Code Git Bash

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e20_topology_disruption.py \
  --runs 20 --evaluations 100 --population-size 20 \
  --paths-per-pair 12 --high-usage-links 3 --uniform-links 3 \
  --route-skips 1 3 --seed-start 62000 --event-seed 72020 \
  --bootstrap 1000
python scripts/run_e20_evidence_check.py
```

Results in `results/E20_topology_disruption/`:

| Output | Role |
|---|---|
| `events.csv` | Explicit link/route changes, exact post-event oracle and greedy costs |
| `runs.csv` | Every initial and post-event placement, objective calls, raw and safeguarded adaptation scores |
| `summary.csv` | Per-topology, per-event-type GA/BPSO/random comparison |
| `paired_bootstrap.csv` | Seed-clustered exploratory gain intervals |
| `deterministic_references.csv` | Frozen and fresh greedy, exact reference |
| `adaptive_recovery.png` | Frozen vs fresh restart vs safeguarded coverage |
| `manifest.json` | Topology SHA-256, route SHA-256, seeds, selection rules, hashes, computational budgets |

The integrity checker independently reconstructs all event scenarios, recomputes all recorded placement coverage and exact oracles, and checks output hashes. This is **algorithm and evidence verification**, not field validation.

## Suggested critical-analysis questions (answer in your own assessment writing)

- Which event class leads to the largest static-versus-safeguarded difference, and why does that depend on the graph?
- When does the fresh restart perform worse than keeping the incumbent? What does that imply for algorithm restarts without memory?
- Does a small route-coverage increase warrant 100 further objective evaluations and sensor redeployment?
- When does greedy reach the exact optimum with fewer evaluations? On which AARNet disruptions does greedy fall short?
- How might excluding bridge failures, assuming perfect event knowledge, or renormalising disrupted path weights bias conclusions?
- Why are these not real IDS recall or measured physical link-failure resilience results?
