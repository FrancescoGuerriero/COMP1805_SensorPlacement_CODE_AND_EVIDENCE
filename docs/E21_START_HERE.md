# E21 — Bridge Failures, Partitions and Cascading Link Failures

Use **your existing COMP1805_SensorPlacement repository**. This update has no enclosing folder and preserves E01–E20.

## Install (Git Bash in VS Code)

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
git status --short
unzip -o ~/Downloads/COMP1805_E21_NETWORK_PARTITIONS_VERIFIED.zip -d .
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e21_evidence_check.py
```

The archive contains **precomputed E21 results** produced on the historical topology-derived graphs. Your original CIC-IDS2017 CSVs are NOT included or required for E21. Review any local edits before the ZIP overwrite.

## Reproduce experiment

```bash
python scripts/run_e21_partition_cascades.py \
  --runs 20 --evaluations 100 --population-size 20 \
  --paths-per-pair 12 --bridge-count 2 --cascade-pairs 2 \
  --triple-count 1 --seed-start 82100 --bootstrap 1000
python scripts/run_e21_evidence_check.py
```

Outputs: `results/E21_partition_cascades/`.

## What E21 measures

E20 **excluded bridges** to keep all graph nodes connected. E21 deliberately tests single-bridge cuts, **two individually non-bridge links failing together**, and three-link cascades. All failures are simulated and selected in advance for high structural/demand impact; they do not estimate real-world failure probability.

**Crucial accounting rule:** The denominator remains **all original entry–target pairs**. If a route is disconnected, its pair contributes zero rather than being excluded or renormalised. The `reachable_demand` column is an **upper bound** on `*_monitored_demand`. Report `*_given_reachable` separately if you want to discuss only the surviving paths.

Unreachable traffic cannot be recovered by moving sensors. Safeguarded re-optimisation can improve only traffic still physically connected, and requires 100 **additional** optimiser evaluations after an event, plus the incumbent assessment. Exact enumeration is an offline reference, not a budget-matched method.

**Scope:** Internet Topology Zoo provides historical connectivity only. The endpoints, path probabilities, network failures, IDS placement and behaviour are simulated. This is *not* live provider-network validation.

Read `docs/E21_Bridge_Partition_and_Cascade_Methodology.md` for definitions, design and limitations.
