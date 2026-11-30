# E12 — Empirical flow-level IDS validation (optional)

## Why the E11 warning exists

Previous stages measure **weighted simulated attack-path intersection** on historical Topology Zoo backbone graphs. The values are NOT empirical IDS detection accuracy. A program cannot make that limitation disappear by changing its preflight label.

## The additional empirical experiment

Use original *CIC-IDS2017* labelled flow CSVs from the **Canadian Institute for Cybersecurity (UNB)**:
https://www.unb.ca/cic/datasets/ids-2017.html

- Monday: benign flows for an **unsupervised Isolation Forest** reference detector.
- Tuesday: disjoint day's labelled benign/attack flows for **held-out evaluation**.
- The script samples up to 30,000 benign Monday flows for fitting and benign threshold calibration; it evaluates **all Tuesday flows**, in chunks, at a threshold selected without looking at Tuesday labels.
- Report **attack recall, false-positive rate, precision, F1 and class distribution**; measured F1 may be poor and must never be concealed.
- The script records input SHA-256s, the exact feature list, seed, confusion matrix counts, calibration threshold, sample sizes and provenance limitations.

This is a small empirical diagnostic of **flow-level attack detection** only. It does **not** experimentally verify the sensor placements selected by GA/BPSO on AARNet, GÉANT or GARR: those networks have neither compatible recorded traffic routes nor measured IDS alerts. No mapping between the two datasets is claimed.

## Windows 11 — VS Code Git Bash

Download the official data, put the two original CSV files into `data/cicids2017/`, then:

```bash
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python scripts/run_e12_empirical_ids.py \
  --train-csv 'data/cicids2017/Monday-WorkingHours.pcap_ISCX.csv' \
  --eval-csv 'data/cicids2017/Tuesday-WorkingHours.pcap_ISCX.csv'
python scripts/run_e11_submission_preflight.py
```

Outputs: `results/E12_empirical_ids/metrics.json`. Do not replace the real data with arbitrary fabricated CSVs just to turn a warning green.

## Report interpretation (student planning prompts)

- Why is *observability* a different concept from *correct detection*?
- What network-path and deployed-sensor evidence would be needed to validate the placement decisions empirically?
- Which measured detector metrics apply only to CIC-IDS2017 flows, and which placement results apply only to Topology Zoo scenarios?
- Is the empirical reference experiment necessary for the 1,800-word report, or is an explicit, well-argued limitation more defensible?

**Cite**: Sharafaldin, I., Habibi Lashkari, A. and Ghorbani, A.A. (2018) 'Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization', *ICISSP 2018*.
