# E13 — Interpretation of the user's observed run (18 November 2026)

**Source:** user-provided Git Bash console log, E13 run with 100 benign and 100
attack-labelled CIC-IDS2017 feature messages per topology, a Monday benign
Isolation Forest training sample of 6,000, and fixed placement seed. Raw E13
result CSVs and hashes were **not provided with that console log**; the preflight
must validate them locally on the user's machine before any provenance claim.

| Topology and method | Visible messages / 200 | Attack recall | False-positive rate |
|---|---:|---:|---:|
| AARNet: GA, BPSO, random and greedy | 179 | 1% | 6% |
| GÉANT: GA, greedy | 133 | 1% | 3% |
| GÉANT: BPSO | 111 | 1% | 3% |
| GÉANT: random | 85 | 0% | 2% |
| GARR: GA, BPSO, greedy | 161 | 1% | 4% |
| GARR: random | 112 | 1% | 4% |

Each topology uses a 50/50 class-balanced sample, so precision is not a
population-prevalence estimate. An attack recall of 1% means 1/100 labelled
attack records triggered a deployed virtual sensor alert. Repeated identical
results across placements should not be described as independent validation
because the traffic sample, emulator routes and classifier are shared.

**Diagnostic requirement:** `python scripts/run_e13_results_diagnostic.py`
recomputes the confusion matrix after checking the recorded E13 manifest and
receipt files, then separates attacks whose routes miss the selected sensors
from those that the sensors observe but do not alert on. The console log does
**not** provide the observed-attack subset counts, so the two false-negative
causes cannot be calculated from the console alone.

**Do not equate** E07 weighted simulated path coverage, E13 emulator visibility,
and CIC flow anomaly-classifier recall. These are distinct outcomes.

**Physical network evidence is not available.** The testbed transmits CIC
flow-feature JSON over localhost TCP relays arranged into historical graph
shapes. It is neither an actual IDS on the historical provider networks nor a
replay of their original packets. The preflight records field validation as
`LIMITATION / NOT PERFORMED`, never `PASS`. This documents the boundary of the
research without fabricating field observations or obscuring the result.

To substantiate real physical deployment, a researcher would need explicit
authorisation and timestamped operational routing, per-sensor PCAP/flow logs,
alert events and independently established traffic labels. This has not been
performed, so the coursework should focus on the reproducible simulation and
instrumented emulator rather than make field-effectiveness claims.
