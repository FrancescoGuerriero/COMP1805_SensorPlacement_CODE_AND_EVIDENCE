# E23 — Minimax Sensor Placement and Hypothetical Failure-Probability Sensitivity

This extension uses the same canonical `COMP1805_SensorPlacement` project and preserves E01–E22.

## Why
E22's train-scenario risk objective was not consistently better on held-out network disruptions. E23 checks whether that negative result depends on the choice of **risk function** or the **assumed event probability distribution**.

## Execute in Git Bash (Windows, VS Code)

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e23_evidence_check.py
```

To reproduce the full experiment:

```bash
python scripts/run_e23_minimax_probabilities.py \
  --runs 15 --evaluations 100 --population-size 20 \
  --paths-per-pair 12 --seed-start 92300 --event-seed 72200 \
  --bootstrap 1000
python scripts/run_e23_evidence_check.py
```

Outputs: `results/E23_minimax_probability/` (CSV, PNG, SHA-256 manifest). The archive already contains recorded results.

## Distinctions you must maintain

- **Minimax:** maximise *minimum* weighted coverage across six **training** scenario conditions.
- **Probability-weighted:** maximise a weighted average of coverage across six training conditions. Uniform, bridge-focused and high-usage-focused weights are analyst-assigned; they do **not** estimate observed failures.
- **Held-out:** eight separate disruption scenarios, scored only after placement selection. They are distinct scenarios but not unseen physical networks or a blind previously unpublished holdout: these event rules were already used in E22.
- **Cost:** every risk-aware fitness candidate invokes six scenario coverages; nominal GA gets 600 candidate evaluations for a comparable 600 raw coverage calls per run. Exact training enumeration is a separate offline reference.
- **No field-validation claim:** all disruptions, paths, security demand and event probabilities are hypothetical on historical Topology Zoo connectivity.

See `docs/E23_Minimax_and_Failure_Probability_Methodology.md` for mathematical definitions and interpretation prompts.
