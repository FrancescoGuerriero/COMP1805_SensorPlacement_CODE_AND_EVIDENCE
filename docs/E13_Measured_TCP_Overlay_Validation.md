# E13 — Instrumented topology-based sensor visibility and flow anomaly alerts

## Research question and precise evidence scope

Can GA/BPSO-chosen sensor positions intercept **actually relayed application-layer flow records** in a reproducible, locally emulated network, and how often do recorded virtual sensors issue anomaly alerts when the records represent benign/attack-labelled CIC-IDS2017 flows?

**This is NOT a reconstruction of network telemetry captured on AARNet, GÉANT, or GARR.** Those topology files contain connectivity metadata; they do not include packet traces, routing policies, installed IDS sensors, or provider alerts. E13 validates a *software-emulated deployment* on each graph, not an operational network. Do not report the E13 detection rates as measured accuracy of actual provider sensors or label them real traffic replays. The packets are **JSON feature vectors extracted from real labelled flow CSVs**, transmitted through local TCP relays; the original malicious packets/payloads are not replayed.

## Method

1. Fix four sensor placements on each topology *before* seeing E13 alert results: GA reference, BPSO reference and random reference from E09 seed 81805, plus the greedy placement.
2. Fit one Isolation Forest using **Monday benign** features only; calibrate the score threshold using held-out Monday benign observations (nominal 5% benign calibration anomaly rate).
3. Draw a seeded, balanced set of genuine **Tuesday** attack and benign flow records; labels remain outside the TCP transport. The fixed sample provides a controlled measurement, **not** an estimate of natural attack prevalence; precision/F1 are sample-composition-dependent.
4. Map each sampled flow to random scenario entry and protected target nodes and route it over **unweighted shortest paths**, not E07's weighted set of attack paths. This deliberately adds a different routing-policy assumption but **does not make the routing empirically observed on the original networks**.
5. Start real `127.0.0.1` TCP listeners, one per graph node, and forward the JSON feature frame from the chosen entry to its target. Every relay records its flow ID, node, hop index, bytes received, and SHA-256 of the received feature payload. Check every hop and next-hop graph edge. TCP is real; the topology is logically emulated.
6. Record feature messages actually received at the chosen virtual sensor nodes. Apply the previously fitted Isolation Forest **offline to those observed frames only**; write individual sensor anomaly scores and alerts, and aggregate *end-to-end* confusion matrices. A flow not visible to the chosen sensors cannot produce a network alert.
7. Compare per-method **measured virtual visibility**, attack detection recall, false-positive rate, precision and F1. This assessment is separate from E07's *weighted hypothetical path coverage* objective. Do not treat these objectives as interchangeable.

## Run in VS Code Git Bash (Windows 11)

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pytest -q

python scripts/run_e13_overlay_validation.py \
  --train-csv "data/cicids2017/MachineLearningCSV/MachineLearningCVE/Monday-WorkingHours.pcap_ISCX.csv" \
  --eval-csv "data/cicids2017/MachineLearningCSV/MachineLearningCVE/Tuesday-WorkingHours.pcap_ISCX.csv" \
  --flows-per-class 100 --train-size 6000

python scripts/run_e11_submission_preflight.py
```

This sends 200 flow-feature frames through **each** of AARNet, GÉANT 2012 and GARR 2012 (so 600 successful routed messages are expected). For meaningful evaluation, consider additional seeds and non-shortest-path routing policies; single-seed E13 evidence is demonstrative, not conclusive. The actual runtime depends on your machine. If the original CSVs have different names, use `find data/cicids2017 -type f -name '*.csv'` to locate them.

## Output and audit

- `results/E13_overlay_validation/manifest.json` — original input hashes, predefined comparison methods, independent route policy, measured traffic mode, data-leakage declarations and scope limitations.
- `results/E13_overlay_validation/<topology>/route_manifest.json` — flow routes and topology SHA-256.
- `.../hop_observations.csv` — **actual application-level TCP relay receipts** for each hop. These are not router PCAP observations.
- `.../sensor_observations_and_alerts.csv` — anomaly scores/alerts computed from actually received feature frames at predefined virtual sensor nodes.
- `.../per_flow_results.csv` — ground truth (never transmitted) joined with observed visibility and alert status for assessment.
- `.../summary.csv` — aggregate performance. A second top-level summary combines networks; `attack_visibility.png` and `attack_recall.png` plot only genuinely executed overlay outcomes.

The E11 preflight checks hashes, graph-edge-valid routes, end-to-end receipt completeness, per-method visibility and alert provenance, and confusion-matrix recomputation. **It returns PASS for the software-emulated validation only if the real local results are present and pass these checks.** It explicitly records live physical-network validation as **LIMITATION / NOT PERFORMED** rather than silently passing it. The scope is unchanged; this is not field validation.

## Main threats to validity

- *Construct validity*: selected sensors receive **flow feature telemetry in an overlay**, not actual packets routed by the historic operators; a fixed classifier is not Suricata or Zeek deployed on live interfaces.
- *External validity*: the CIC-IDS2017 network and its traffic classes differ from the historic topology providers; feature profiles have no established mapping to these networks.
- *Routing*: E13 chooses synthetic entry/target pairs and shortest paths. Modelled routes are not observed Internet paths. Every measured relay is an observation of this chosen route, not independent routing evidence.
- *Internal validity*: Monday benign training and Tuesday evaluation avoid same-row train/test leakage, but the benchmark reflects known CIC-IDS2017 limitations; dataset labels cannot establish real-world performance. Sampling equal attack/benign classes distorts real prevalence.
- *Optimisation vs detection*: sensor-placement GA/BPSO were optimised for E07 weighted hypothetical paths, not E13's observed shortest-path traffic/alerts. Apparent differences can be caused by routing and source-target mapping.
- *Statistical reliability*: one traffic routing seed and one sampled dataset are insufficient for broad inferential claims. Further independent-seed replications and traffic routing policies would strengthen E13.

**Responsible conclusion:** E13 can resolve the narrow "no observed sensor visibility or IDS alerts" shortcoming **inside an instrumented network emulator**, but it cannot establish real-world sensor-placement efficacy on historical topology providers. Retain that latter warning.

## Post-run diagnosis and field-validation boundary

Use `python scripts/run_e13_results_diagnostic.py` on completed results to
separate (1) attacks whose emulator route bypassed every selected virtual sensor
from (2) attacks which reached a sensor but produced no anomaly alert. The
second category diagnoses the detector, not placement. The diagnostic checks the
E13 manifest and source file hashes before reporting results.

**Field deployment is not performed.** Independent validation on a real
operational network would require permission to deploy IDS sensors or obtain
verifiable sensor-interface packet receipts, independently observed network
routes, packet/flow ground truth, and security alerts matched by time/flow ID.
A localhost software relay network cannot substitute for such evidence.
