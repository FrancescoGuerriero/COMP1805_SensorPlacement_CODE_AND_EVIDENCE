# COMP1805_SensorPlacement

**Evolutionary Cybersecurity Sensor & Defensive-Control Placement**  
**Module:** COMP1805 Natural Computing  
**Document revision:** 30 November 2026  
**Experiment coverage described in this README:** E01–E25 (latest documented stage: E25, dated 19 November 2026)


## 1. Research aim

Find useful locations for a limited number of cybersecurity monitoring sensors in a graph while balancing simulated attack-path coverage, sensor budget, robustness to failures and computational cost. Later experiments extend this to Pareto optimisation, predeployment risk and generalisation to additional historical network topologies.

A network is represented by `G = (V, E)`, and a placement by a binary vector `x ∈ {0,1}^|V|`, where `x_i = 1` indicates a sensor at eligible node `i`. For `N` eligible nodes, there are `2^N` unconstrained binary placements; an exactly-`k` experiment has `C(N,k)` feasible placements before other constraints.

For the original weighted path-observability model, a placement covers a simulated path if the path intersects at least one selected sensor. Its coverage score is not detector recall, intrusion-detection accuracy, real attack interception or a measured historical property of the network.

## 2. Project status at a glance

| Stage | Scope | Evidence / interpretation |
|---|---|---|
| E01 | Abilene source graph and simulated security scenario | Graph, routes and metadata |
| E02–E04 | Random, degree-based and greedy baselines | Includes exact small-instance verification |
| E05 | Binary Particle Swarm Optimisation (BPSO) | Equal-budget random comparison and budget sweep |
| E06 | Genetic Algorithm (GA) | Equal-budget GA/BPSO/random comparison |
| E07 | Larger AARNet, GÉANT and GARR graphs | Multiple evaluation budgets; exact references |
| E08 | Parameter sensitivity | Six predeclared experiments (E08-A–F) |
| E09 | Previously unused seeds and one-sensor failure | Stochastic repeatability; post hoc failure coverage |
| E10 | Evidence audit | Checks recorded E07–E09 results; no new optimisation |
| E11 | Coursework preparation and preflight | Worksheets and checks; not assessed prose |
| E12 | CIC-IDS2017 labelled-flow IDS validation | Separate from topology placement validation |
| E13 | Locally measured TCP overlay emulation | Observed local relay receipts; **not physical-network deployment** |
| E14 | IDS threshold diagnostic | Descriptive threshold sensitivity, not independent threshold optimisation |
| E15 | Sensor-budget and route-set stress tests | 1,215 simulated stochastic runs |
| E16 | Day-separated supervised IDS and overlay follow-up | Requires original CIC-IDS2017 CSVs |
| E17 | Post-run E16 audit | Checks real local outputs; no retraining |
| E18 | Paired E15 uncertainty synthesis | Retrospective analysis, not new observations |
| E19 | Multi-objective Pareto sensor placement | NSGA-II-style search and exact fronts |
| E20 | Simulated link outages and route changes | Frozen, restarted and safeguarded placements |
| E21 | Partition and cascading-link failures | Tracks disconnected demand explicitly |
| E22 | Risk-aware predeployment scenarios | Six training and eight held-out simulated scenarios |
| E23 | Maximin / assumed failure-probability sensitivity | Cost-matched controls; hypothetical probabilities |
| E24 | Distributionally robust placement | L1/total-variation uncertainty set and held-out scenarios |
| **E25** | **External-topology generalisation** | **NSFNET, CANARIE and JANET; research materials and audit** |

**Latest documented milestone — E25 (19 November 2026):** three additional historically sourced networks; six new training and eight different held-out simulated scenarios per topology; five methods, 15 seeds, **225 stochastic runs** and **135,000 primitive scenario evaluations**. The supplied README reports that an archive extraction passed **163 tests** plus E23/E24/E25 evidence audits. Those figures are *reported historical checks*, not tests rerun while editing this file.

**Key negative finding:** E22 risk-aware methods **did not consistently outperform** cost-matched nominal search. The small E05/E06 Abilene benchmark reached the exact optimum under high evaluation budgets for multiple methods; that result **does not establish GA or BPSO superiority**.

## 3. Data and experimental validity

The current results support **controlled optimisation under stated modelling assumptions**. The third column specifies the additional evidence needed to assess operational validity; these validations have **not** been completed.

| Source / component | Current evidence | Outstanding validation required |
|---|---|---|
| Internet Topology Zoo graphs | Historically sourced network connectivity | Observed traffic, routing information and measured sensor visibility |
| Abilene (`2005_02`) | An 11-node, 14-undirected-link derived graph used as a small optimisation benchmark | Packet-level monitoring in a representative emulated network; this would not itself demonstrate live Abilene deployment |
| AARNet, GÉANT 2012, GARR 2012 | Larger-topology graph-optimisation comparisons (19/24, 40/61 and 61/75 nodes/edges respectively) | Measured packet or flow visibility on realistically routed traffic |
| NSFNET, CANARIE, JANET Backbone (E25) | Generalisation across additional historically sourced topology structures | Independent, observed traffic conditions and measured changes in attack distributions |
| Simulated entries, targets, paths and weights | Reproducible simulated graph-coverage objectives | Comparisons against independently observed attacks and deployment conditions; direct IDS evaluation |
| CIC-IDS2017 original labelled flow CSVs | Separate empirical intrusion-classification experiments | Validated flow-to-route and flow-to-sensor mapping; the CSVs alone do not establish this |
| E13/E16 localhost TCP overlay | Locally measured relay receipt/alert behaviour under emulation | Packet-level replay and independently tested network deployment behaviour |
| Simulated outages and event probabilities (E20–E25) | Stress, uncertainty and sensitivity analyses under assumptions | Calibration and hold-out testing against independently documented failure events and probabilities |

**Interpretation boundary:** Simulated attack-path coverage, observed localhost relay visibility and empirical IDS classification scores measure distinct outcomes. A sensor observing a route does not mean the IDS detects the attack. Emulation can help test some deployment mechanisms but cannot, by itself, establish real provider-network performance.

Data provenance: see [`ATTRIBUTION.md`](ATTRIBUTION.md), the [Internet Topology Zoo repository](https://github.com/mroughan/InternetTopologyZoo) and Knight *et al.* (2011), [*The Internet Topology Zoo*](https://doi.org/10.1109/JSAC.2011.111002).

### Proposed follow-up validation (not implemented)

These are **research proposals only**, not E26–E28 experiments already run or included in the E01–E25 validation totals:

| Proposed stage | Research question and approach | Evidence needed |
|---|---|---|
| **E26 — Packet-level placement validation** | Reproduce selected historical graph structures within a controlled network emulator (e.g. Mininet); route labelled benign/attack traffic past sensor placements obtained by GA, BPSO and greedy search | Packet captures, ground-truth paths, observed-versus-predicted flow coverage, equal-budget algorithm comparisons |
| **E27 — Joint placement and IDS validation** | Feed traffic visible at selected sensors into a real IDS and compare detection precision, recall, F1 and false-positive rates across placements | Independent attack labels, matched traffic and detector settings, packet-level sensor-to-alert traceability |
| **E28 — Empirical disruption/generalisation study** | Where licensed, appropriate operational data are available, estimate disruption frequencies from training observations and test nominal, minimax and robust placements on held-out failures | Documented outage provenance, time-separated held-out events, calibration diagnostics and uncertainty intervals |

**Feasibility and caveats:** E26/E27 require new software implementation and validation. E28 depends on obtaining independent operational evidence and may not be feasible with public topology graphs alone. Neither extending the simulation nor adding hypothetical probabilities can establish historical attack paths, actual outage frequencies or operational IDS effectiveness. The accepted project evidence currently ends at **E25**.

## 4. Set up on Windows 11 / VS Code / Git Bash

Open **the existing canonical** `COMP1805_SensorPlacement` directory in VS Code, and from its root run:

```bash
py -3 -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

For a first run of the baseline experiments:

```bash
python scripts/run_e01.py
python scripts/run_baselines.py --random-runs 30 --seed 1805
python scripts/run_bpso.py --runs 30 --swarm-size 20 --evaluations 400 --seed 1805
python scripts/run_ga.py --runs 30 --population-size 20 --swarm-size 20 --evaluations 400
```

An existing virtual environment need not be recreated. The original README also documents `bash setup.sh` for a fresh checkout; inspect that script before running it, since it may execute several experiments. Avoid extracting another `COMP1805_SensorPlacement/` folder *inside* the existing project root.

### Optional empirical dataset

For E12–E17 obtain the **original** CIC-IDS2017 files from the [Canadian Institute for Cybersecurity](https://www.unb.ca/cic/datasets/ids-2017.html). Local data may be stored under `data/cicids2017/`, including `MachineLearningCSV/MachineLearningCVE/`. Original CSVs are not included with the repository and are ignored by Git. E16/E17 conclusions require genuine local experiment outputs rather than synthetic unit-test fixtures.

## 5. Experiment commands and evidence checks

Run the commands below **from the repository root**, selectively. Some optimisation stages are computationally expensive; evidence checks inspect existing outputs and are not substitutes for fresh runs.

### Early comparisons: E05–E11

```bash
python scripts/run_e05_budget_sweep.py --runs 30 --swarm-size 8 --evaluation-budgets 8 13 20 40 100 400
python scripts/run_e06_budget_sweep.py --runs 30 --population-size 8 --swarm-size 8
python scripts/run_e07_larger_topologies.py --runs 30 --evaluations 100
python scripts/run_e07_larger_topologies.py --runs 30 --evaluations 40 --output-root results/E07_budget40
python scripts/run_e07_larger_topologies.py --runs 30 --evaluations 400 --output-root results/E07_budget400
python scripts/summarize_e07_budgets.py
python scripts/run_e08_parameter_sensitivity.py --runs 30 --evaluations 100
python scripts/run_e09_seed_robustness.py --runs 30 --evaluations 100
python scripts/run_e10_evidence_audit.py
python scripts/run_e11_submission_preflight.py
```

- E05/E06: on the small Abilene case there are **21** possible two-sensor choices and the exact optimum is **70.3772%** weighted simulated path coverage. At 400 evaluations, all 30 runs of GA, BPSO and equal-budget random search reached that optimum; smaller evaluation budgets are more informative.
- E07: sourced larger graph topology, simulated security roles; a deterministic greedy reference reached the exact optimum in the described scenarios.
- E09: seeds `81805–81834` test stochastic repeatability on the **same** E07/E08 scenarios, not generalisation to new networks.
- E10: evidence audit of previous results. E11: coursework and submission preparation checks, not new optimisation findings.

### Empirical and simulated stress work: E12–E18

```bash
# E12 uses genuine original local CSVs; example relative paths:
python scripts/run_e12_empirical_ids.py \
  --train-csv data/cicids2017/Monday-WorkingHours.pcap_ISCX.csv \
  --eval-csv data/cicids2017/Tuesday-WorkingHours.pcap_ISCX.csv

# E13 and E16 have additional local data options: consult their guides first.
python scripts/run_e13_overlay_validation.py --help
python scripts/run_e13_results_diagnostic.py
python scripts/run_e14_e15_evidence_check.py
python scripts/run_e15_scenario_stress.py --runs 15 --evaluations 100
python scripts/run_e17_postrun_audit.py --class-breakdown
python scripts/run_e18_statistical_synthesis.py
```

E14 example using the documented nested local CSV structure:

```bash
python scripts/run_e14_threshold_diagnostic.py \
  --train-csv 'data/cicids2017/MachineLearningCSV/MachineLearningCVE/Monday-WorkingHours.pcap_ISCX.csv' \
  --eval-csv 'data/cicids2017/MachineLearningCSV/MachineLearningCVE/Tuesday-WorkingHours.pcap_ISCX.csv'
```

Read [`E16_START_HERE.md`](E16_START_HERE.md), [`docs/E16_Supervised_Validation_and_Observed_Overlay.md`](docs/E16_Supervised_Validation_and_Observed_Overlay.md) and the E17 audit guide for the exact day-separated training/evaluation design. E15 records **1,215 stochastic runs** and **121,500 optimisation objective evaluations**. E18 analyses those records retrospectively.

### Advanced optimisation and robustness: E19–E25

```bash
# Multi-objective search
python scripts/run_e19_multiobjective_placement.py --runs 30 --budgets 100 400
python scripts/run_e19_evidence_check.py

# Simulated topology disruptions and connectivity failures
python scripts/run_e20_topology_disruption.py
python scripts/run_e20_evidence_check.py
python scripts/run_e21_partition_cascades.py
python scripts/run_e21_evidence_check.py

# Predeployment risk and robust objectives
python scripts/run_e22_evidence_check.py
python scripts/run_e23_minimax_probabilities.py --runs 15 --evaluations 100
python scripts/run_e23_evidence_check.py
python scripts/run_e24_distributionally_robust.py --runs 15 --evaluations 100
python scripts/run_e24_evidence_check.py

# E25: external-topology generalisation
python scripts/run_e25_ood_validation.py
python scripts/run_e25_evidence_check.py
```

Selected details worth preserving:

- **E19:** variable sensor budget of 1–3; nominal coverage, worst single-sensor-failure coverage and sensor count; exact Pareto front as reference. **360 recorded runs**.
- **E20:** 24 simulated disruptions across the three larger E07 graphs; compare frozen placements, restarted optimisation and safeguarded restarts. A restart may be worse than retaining the incumbent.
- **E21:** 15 predeclared physical-graph cut scenarios, including bridges and cascades. Disconnected entry–target demand is counted as zero coverage; moving sensors cannot restore disconnected routes.
- **E22:** six training and eight held-out simulated disruptions per topology. No consistent advantage for risk-aware search over cost-matched nominal controls.
- **E23:** worst-case (maximin) and hypothetical probability-weighted objectives; **360 runs** and **216,000 raw scenario-coverage calculations**.
- **E24:** worst expected simulated coverage over an L1/total-variation uncertainty set; **405 runs** and **243,000 raw optimisation scenario-coverage calls**. Event distributions are assumptions, not observations.
- **E25:** previously unused NSFNET, CANARIE and JANET Backbone topologies, with six new training scenarios and eight distinct held-out scenarios; **225 runs** and **135,000 primitive scenario evaluations**. Independent evidence audit is available.

**Fair comparison principle:** compare algorithms on the same instances, objective, budget and seeds where the experimental design calls for pairing. Distinguish full objective evaluations from primitive per-scenario evaluations and from separate exact-oracle calculations. Do not infer general superiority from a saturated tiny search space.

## 6. Where to find results and research materials

The following paths are documented in the uploaded README; check the local checkout before relying on them:

| Location | Contents |
|---|---|
| `results/comparison/` | Original baseline tables, comparisons, greedy placement graph and exact small-graph reference |
| `results/E05_bpso/`, `results/E06_ga/` | GA/BPSO runs, summaries, budget sweeps |
| `results/E09_seed_robustness/` | Paired seed analysis and one-sensor failure evidence |
| `results/E10_evidence_audit/` | Audit of prior experiment files |
| `results/E15_scenario_stress/` | Stress-test run records |
| `results/E18_paired_uncertainty/` | Paired comparisons, intervals and manifest |
| `results/E19_multiobjective/` | Pareto fronts, 360 runs and visualisations |
| `results/E22_predeployment_risk/` | Predeployment risk evidence |
| `results/E23_minimax_probability/` | Maximin / hypothetical probability evidence |
| `results/E24_distributionally_robust/` | Distributionally robust results |
| `results/E25_out_of_distribution/` | E25 external-topology generalisation results; `ood_generalisation.png` |
| `report/figures/` | Report-ready figures documented for E25 |
| `report/COMP1805_Complete_Experimental_Research_Dossier.{docx,pdf,md}` | Long-form illustrated **working 

Recommended reading order: [`E16_START_HERE.md`](E16_START_HERE.md), [`E18_START_HERE.md`](E18_START_HERE.md), [`E20_START_HERE.md`](E20_START_HERE.md), [`E21_START_HERE.md`](E21_START_HERE.md), [`E22_START_HERE.md`](E22_START_HERE.md), [`E23_START_HERE.md`](E23_START_HERE.md), [`E24_START_HERE.md`](E24_START_HERE.md), followed by each stage's corresponding `docs/` methodology guide and result manifest. Stage-specific guides are authoritative for run options and exact output schemas.

### Repo organisation (high level)

```text
COMP1805_SensorPlacement/
├── data/topologies/                   # Historic derived graphs
├── data/cicids2017/                   # Original external CSVs (not committed)
├── src/sensorplacement/               # Graph, scenario and optimisation logic
├── scripts/                           # E01–E25 experiments and evidence checks
├── tests/                             # Unit / validation checks
├── docs/                              # Stage-specific methodology and caveats
├── results/                           # Generated experiment outputs
├── requirements.txt
├── setup.sh
└── README.md
```

The diagram is a **conceptual overview**, not a verified exhaustive listing of the current local filesystem.



## E26–E28 — Empirical validation research tools (implementation only)

The project now contains **new, separate measurement-analysis scripts**, not new established empirical findings:

- **E26:** [`scripts/run_e26_linux_packet_lab.py`](scripts/run_e26_linux_packet_lab.py) optionally creates an isolated Linux network-namespace PCAP testbed for benign probes (not verified on the target machine); [`scripts/run_e26_packet_visibility.py`](scripts/run_e26_packet_visibility.py) compares manifest-predicted visibility against measured exact event-ID UDP packet payloads extracted by TShark from independently acquired per-sensor PCAP files. Requires real captures and independently validated routes.
- **E27:** [`scripts/run_e27_joint_detection.py`](scripts/run_e27_joint_detection.py) calculates detection metrics by linking E26 observations to ground-truth labels and independently linked IDS alert exports. It cannot establish alert provenance on its own.
- **E28:** [`scripts/run_e28_empirical_outages.py`](scripts/run_e28_empirical_outages.py) calibrates per-link outage frequencies on externally supplied, UTC-timestamped observed intervals and checks probabilities with a chronological held-out Brier score. Empirical sensor-placement optimisation using those probabilities remains **unimplemented**.

**Status:** None of these stages has a verified, external empirical dataset or legitimate operational result committed. There are no E26–E28 experimental scores to report. Existing E01–E25 archived results are unchanged. Read [`docs/E26_E28_Validation_Implementation.md`](docs/E26_E28_Validation_Implementation.md) for exact inputs, run commands, limitations and test instructions.

```bash
python -m pytest -q tests/test_e26_e28_validation.py
```

## Research dashboard — React frontend and FastAPI

The optional local dashboard is implemented in [`frontend/`](frontend/) and [`api/`](api/). It provides a graphical topology explorer, controlled GA/BPSO/greedy/random/exact placement runs, archived E16/E19/E23/E24/E25 tables and figures, and explicit research-validity notices. **E01–E25 source code and saved results remain unchanged.** New interactive placements are labelled simulations; they are not historic experimental runs or operational IDS measurements.

To run from this repository root (Git Bash, Windows):

```bash
# Terminal 1 — Python API (activate your existing environment first)
source .venv/Scripts/activate
python -m pip install -r api/requirements.txt
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — React frontend
cd frontend
npm install
npm run dev
```

Open **http://127.0.0.1:5173/**. For API checks run `python api/check_api.py` from the repository root; for a frontend production build run `cd frontend && npm run build`. Full instructions are in [`frontend/README.md`](frontend/README.md). Node.js 20+ is required. This demo binds its services to localhost and should not be exposed to public traffic without authentication, concurrency limits and deployment hardening.
