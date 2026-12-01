# E22 — pre-deployment risk-aware placement

## Scientific question
Can an optimiser use a fixed set of *simulated* failure scenarios during planning to choose a placement that generalises to held-out disruptions, compared to a nominal-coverage optimiser?

This is a **new experimental question**, not validation of physical deployment on historical Topology Zoo networks.

## Install into the existing COMP1805 folder

```bash
unzip -o ~/Downloads/COMP1805_E22_PREDEPLOYMENT_RISK_VERIFIED.zip -d .
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e22_evidence_check.py
```

## Reproduce E22

```bash
python scripts/run_e22_predeployment_risk.py \
  --runs 20 --evaluations 100 --population-size 20 \
  --paths-per-pair 12 --seed-start 92200 --event-seed 72200 \
  --bootstrap 1000
```

New outputs: `results/E22_predeployment_risk/`.

### Primary interpretations

- GA/BPSO risk variants optimise `0.65 mean + 0.35 lower-quartile coverage` on SIX selected training scenarios.
- EIGHT disjoint, different simulated events are held out from the placement scoring objective.
- Equal *candidate* budget does **not** imply equal computation: one risk fitness call computes SIX topology-specific coverages. Nominal 600-candidate controls provide a roughly matched count of scenario coverage calls.
- The held-out exact oracle is a **retrospective upper bound**, never consulted during placement selection.
- On all three networks, risk-aware GA is **below** the compute-matched nominal GA on held-out risk score. This should be reported, not re-tuned on the holdout events.
- Event scenarios do not carry observed occurrence probabilities. Simulated monitoring coverage is not empirical IDS accuracy.

The archive has no original CIC-IDS2017 CSVs (these remain on the user's local PC); E22 does not need them.
