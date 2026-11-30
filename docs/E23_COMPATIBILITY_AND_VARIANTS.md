# E23 — Canonical protocol and preserved legacy protocol

Two distinct E23 files were present in the supplied documentation ZIP. **Both are retained without modification**, because they describe different experimental designs and should not be silently merged.

| Aspect | Canonical E23 | Legacy E23 failure-priors variant |
|---|---|---|
| Guide | [Probability methodology](E23_Minimax_and_Failure_Probability_Methodology.md) | [Prior sensitivity](E23_Minimax_and_Failure_Prior_Sensitivity.md) |
| Training / held-out disruptions per topology | **6 / 8** | **8 / 6** |
| Experiment script | `scripts/run_e23_minimax_probabilities.py` | `scripts/run_e23_failure_probability_sensitivity.py` (not in distributed E25 project ZIP) |
| Results directory | `results/E23_minimax_probability/` | `results/E23_failure_priors/` (local legacy tree only, if present) |
| Exact references | `results/E23_minimax_probability/exact_training_references.csv` | Legacy references as described in its guide |
| Shared audit | `scripts/run_e23_evidence_check.py` | Legacy `audit(output_root=...)` compatibility supported by updated audit code |

## What was fixed

The earlier failure `TypeError: audit() got an unexpected keyword argument 'output_root'` came from a locally retained legacy E23 test. The E25 package updates the E23 evidence-audit interface to accept the legacy keyword and check its own structural ledger. It does not convert the two experimental designs into one dataset. On a clean extract of E25, the recorded 163 tests passed; any additional untracked local tests remain separate and should be evaluated on their own merits.

**Do not cite** legacy E23 numbers against canonical E23 numbers without identifying different scenario splits and candidate budgets. The canonical method and `results/E23_minimax_probability/` are the appropriate source for the E23 comparisons in the E25 comprehensive dossier.
