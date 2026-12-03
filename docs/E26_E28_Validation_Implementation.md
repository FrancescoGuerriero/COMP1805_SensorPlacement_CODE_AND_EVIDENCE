# COMP1805 E26–E28: Measured validation extensions

## Research status (3 December 2026)

**Implementation and schema/unit tests added. No operational data, independent network traces, PCAP measurements, IDS-alert mappings or empirical outage series have yet been supplied or verified.** Accordingly there are no legitimate numerical E26–E28 research findings at this stage. Previous E01–E25 published experimental evidence remains independent and unchanged.

These tools fail if their required external measurements are absent. Unit tests use artificial, explicitly labelled data and **must not** be cited as experimental findings. E26–E28 are designed for a controlled local laboratory or appropriately permissioned records only.

## E26 — Measured packet visibility against predicted graph coverage

Script: `scripts/run_e26_packet_visibility.py`

**Inputs** (independently captured):

1. Historical derived topology JSON, with node identifiers corresponding to the emulated nodes.
2. `events.csv` with columns `event_id,entry,target,path_nodes,label`; `path_nodes` is a **verified recorded** route separated by semicolons, not an inferred shortest path. Example header only:
   `event_id,entry,target,path_nodes,label`
3. One **real PCAP or PCAPNG per selected sensor**, collected using tcpdump/TShark in an authorised controlled network. Transmit UDP probe payloads that consist of an exact ASCII `event_id` (8–64 alphanumeric, underscore or hyphen characters). Capture at sensors with independently checked interface selection.

Install Wireshark/TShark and provide the program on PATH. From the project root:

```bash
python scripts/run_e26_packet_visibility.py \
  --events /path/to/recorded_events.csv \
  --topology data/topologies/Abilene_derived.json \
  --capture 1=/path/to/sensor1.pcapng \
  --capture 7=/path/to/sensor7.pcapng \
  --output results/E26_packet_visibility
```

**Outputs:** `observations.csv` (one row per ground-truth probe, predicted vs captured visibility, sensor IDs and unexpected sensor observations) and `manifest.json` (input SHA-256s, agreement and limitations). A packet observed at an unexpected sensor is counted for review; high agreement alone **does not** prove route authenticity. Do not describe these as real Abilene observations unless sourced from that network.

**Optional local Linux capture harness (implemented, not independently run):** `scripts/run_e26_linux_packet_lab.py` creates one Linux network namespace per graph node, veth links for graph edges, explicit routes along a requested path and PCAP files for nominated sensor nodes. It sends **benign** UDP event-ID probes only, and deletes its namespaces on exit. **Requires an isolated Linux VM or compatible WSL2 setup with root, iproute2, procps (`sysctl`), tcpdump, Python and sufficient namespace/veth support. Do not run on a production network or host.**

For the 11-node Abilene derived graph, a sample graph path is 0→1→10→9. Run from the project root **inside Linux** (not native Windows Git Bash):

```bash
sudo python3 scripts/run_e26_linux_packet_lab.py \
  --topology data/topologies/Abilene_derived.json \
  --path 0,1,10,9 --sensors 1,7 --events 8 \
  --output /tmp/comp1805-e26-lab
```

The generated `events.csv`, `sensor_1.pcap`, `sensor_7.pcap`, and `capture_provenance.json` can then be analysed by E26:

```bash
python3 scripts/run_e26_packet_visibility.py \
  --events /tmp/comp1805-e26-lab/events.csv \
  --capture 1=/tmp/comp1805-e26-lab/sensor_1.pcap \
  --capture 7=/tmp/comp1805-e26-lab/sensor_7.pcap \
  --output /tmp/comp1805-e26-analysis
```

**Validation obligations:** Check `ip route get` within namespaces and independently inspect PCAP frames; verify probe receipt, capture interfaces, possible duplicate frames from `-i any`, and actual TCP/UDP delivery path. A generated route manifest is an intended route, not independent proof of traversal. This harness produces **benign probes, not real attacks**; E27 still requires separately sourced controlled attack and benign trials, detector output and an independently validated alert-to-event mapping. The network namespace harness is a newly added *untested* experimental tool; its successful operation must be established on the target Linux environment before citing measurements.

## E27 — Sensor observation versus detection

Script: `scripts/run_e27_joint_detection.py`

Required inputs:
- Ground-truth CSV with at least `event_id,label` (`attack` or `benign`).
- The **E26-generated** `observations.csv`.
- `alerts.csv` with columns `event_id,sensor_id,alert`, where `alert` is 0 or 1. Every alert must be linked to a sensor that measured that event. For example, an event with no observed packet cannot have a sensor-specific detection alert.

```bash
python scripts/run_e27_joint_detection.py \
  --events /path/to/recorded_events.csv \
  --observations results/E26_packet_visibility/observations.csv \
  --alerts /path/to/independently_matched_ids_alerts.csv \
  --output results/E27_joint_ids
```

Output `metrics.json` contains TP, FP, FN, TN; precision, recall, F1, false-positive rate; and **attack packet visibility recall**, with explicit distinctions between them. **Native Suricata EVE does not automatically contain a user-defined event_id.** Producing `alerts.csv` requires an independently audited match using timestamps, interface/sensor IDs, five-tuples, packet IDs and detector flow identifiers. This script validates input consistency but does **not** prove the provided alert exports came from an IDS.

## E28 — Historical link outage probability calibration (partial stage)

Script: `scripts/run_e28_empirical_outages.py`

Required externally sourced `outages.csv` columns:
- `timestamp_utc`: timezone-aware ISO 8601 **UTC** time of each observed interval
- `link_u,link_v`: link identifiers present in the specified topology
- `failed`: 0 or 1; **non-failure intervals must be included**
- `source_id`: nonempty identifier for the independently documented observation.

```bash
python scripts/run_e28_empirical_outages.py \
  --outages /path/to/externally_documented_outages.csv \
  --topology data/topologies/Abilene_derived.json \
  --train-ratio 0.7 \
  --output results/E28_empirical_failures
```

This produces `calibration.json` with a **per-link chronological split**, Laplace-smoothed training failure probabilities (Beta(1,1) prior) and held-out Brier scores versus raw-frequency baselines. Requires at least **two training and two test intervals per observed link** and 6 total records. It makes no assumptions about unobserved links or missing intervals. **It does not yet perform empirical robust sensor placement comparisons**; using the calibrated data to reassess E25-style placements remains a separate additional experiment. Externally sourced data must have legitimate reuse permissions and appropriate anonymisation.

## Practical scientific validity gates

| Stage | Code implementation | Real measurement integration | Research result |
|---|---|---|---|
| E26 | PCAP/parser comparison implemented | Awaiting virtual lab capture + independently verified routes | **Not established** |
| E27 | Event-level metrics and referential integrity implemented | Awaiting genuine IDS alerts and verified event–alert linkage | **Not established** |
| E28 | Time-ordered link-failure probability calibration implemented | Awaiting licensed/detailed independent outage observations; sensor-placement evaluation still missing | **Not established** |

### Verifying the code without misrepresenting experimental validity

```bash
python -m pytest -q tests/test_e26_e28_validation.py
python -m pytest -q
```

The tests prove schema checking and computation on synthetic unit-test fixtures, not operational deployment. Always include capture interface, detector version, configuration, topology-to-interface mapping, topology source version, traffic generators, time synchronisation, licence/provenance and independent verification before reporting empirical results.

## Limitations that remain

- Historical topology graphs alone do not give attack-event locations, measured packet routes or observed failures.
- Capturing an exact application-level event token does not establish comprehensive network traffic visibility; packet drops, mirroring behaviour and routing may affect capture.
- Alert association must be independently audited, not inferred merely because an `event_id` appears in a CSV.
- Calibration evaluates observed failure frequencies, not the operational effectiveness of sensor locations.
- No live production ISP test is claimed; isolated lab results would be a separate level of evidence.
