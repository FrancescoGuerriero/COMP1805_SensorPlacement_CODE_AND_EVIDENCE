# E20 — Network Topology Failure and Adaptive Route Robustness

E20 extends the existing E01–E19 canonical project with a reproducible disruption experiment. No separate project clone, no new CIC-IDS2017 download and no physical deployment are needed.

### Update on Windows in Git Bash

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
git status --short
unzip -o ~/Downloads/COMP1805_E20_TOPOLOGY_DISRUPTION_VERIFIED.zip -d .
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e20_evidence_check.py
```

To reproduce E20 numerical results:

```bash
python scripts/run_e20_topology_disruption.py \
  --runs 20 --evaluations 100 --population-size 20 \
  --paths-per-pair 12 --high-usage-links 3 --uniform-links 3 \
  --route-skips 1 3 --seed-start 62000 --event-seed 72020 \
  --bootstrap 1000
```

The integrity checker must print `PASS` for the available E20 results. Full specification and limitations: `docs/E20_Link_Failure_and_Adaptive_Route_Robustness.md`. No results from historic operator networks or live intrusion-detection systems are claimed.
