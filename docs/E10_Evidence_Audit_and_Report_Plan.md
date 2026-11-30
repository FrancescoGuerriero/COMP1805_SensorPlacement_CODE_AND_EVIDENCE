# E10 — Evidence audit and coursework preparation (COMP1805)

**Scope:** Consolidate and verify E01–E09 evidence. This does not run new optimisation searches, select a new best model, or write an assessed report. Students must independently verify, calculate and interpret the results they present.

## 1. Reproduce the technical checks

From the existing project root, in VS Code Git Bash:

```bash
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e10_evidence_audit.py
```

The E10 script **reads existing** E07–E09 result CSV/JSON files. It does not rerun GA/BPSO or require network access. Outputs are in `results/E10_evidence_audit/`:

- `validation_checks.csv`: pass/fail/warning decisions with supporting evidence.
- `cross_stage_reference_checks.csv`: E07 means versus repeated E08 reference configurations.
- `e09_aggregates_recomputed.csv`: independent recomputation of E09 raw-run means and sample SDs.
- `audit_manifest.json`: input file hashes and aggregate counts.
- `coursework_checklist.csv`: assessment-facing work still to complete.
- `evidence_index.csv`: suggested evidence locations for Methods/Experiments/Discussion and wiki figures.

A passing audit means that **these recorded files are internally consistent**. It does NOT prove the correct security model, validity of attack probabilities, statistical significance, optimality of evolutionary search on untested networks, or real IDS detection accuracy.

## 2. Evidence quality: five checks for a defensible result

1. **Source distinction:** network nodes/edges are historically sourced; entry points, protected targets, shortest simple attack paths and weights are simulated.
2. **Fitness definition:** a path is counted when any selected sensor intersects its nodes. Each entry–target pair receives equal total weight; within a pair, shorter paths receive more weight. This is weighted coverage, not measured IDS recall.
3. **Budget fairness:** GA, BPSO and random search share 100 objective-function calls per run for E07–E09. Greedy and exact enumeration require *different* numbers of evaluations and must be reported distinctly.
4. **Experimental independence:** E08 uses discovery seeds 1805–1834; E09 uses confirmation seeds 81805–81834, on **the same** three topologies and simulated path sets. This is stochastic confirmation, not an unseen-network test.
5. **Failure interpretation:** post-hoc robustness removes one installed sensor without replacement. Worst-case means the least coverage of all possible single-sensor removals. This robustness metric was not included in the E09 GA/BPSO optimisation objective.

## 3. Explicit limitations to challenge in your own analysis

- Abilene has only 21 feasible two-sensor configurations; saturation at 400 evaluations makes it weak as a sole benchmark.
- The larger tasks remain mathematically small enough to exhaustively enumerate: AARNet 286, GÉANT 561 and GARR 1,485 feasible placements.
- Greedy matches the nominal exact optimum for all three E07 scenarios; do not claim GA/BPSO outperform greedy.
- Using only the first eight shortest simple paths per entry–target pair, and hypothetical length-dependent weights, creates modelling assumptions that can favour particular nodes.
- Topology Zoo provides historical connectivity, not vulnerability ground truth, incidents, attacker behaviour or empirical IDS sensor-detection rates.
- Three networks, one fixed scenario per network and varying sensor budget (`k=3` on AARNet, `k=2` elsewhere) do not support broad scalability claims.
- Multiple exploratory E08 parameter comparisons can overfit random variation. E09 confirmation is helpful but not a test on independent data.
- GA mutation, crossover and BPSO inertia each influence operators differently, and population size also changes generation count under a fixed evaluation budget.
- Runtime comparisons require identical hardware and the same platform; fitness evaluation calls are the main controlled algorithmic-comparison unit.

## 4. Questions to answer yourself using the evidence

- Why does greedy match the exact nominal optimum in all three networks? Is that guaranteed by the objective or specific to these instances?
- Which of the three networks offers the strongest difference between evolutionary optimisation and random search at 100 evaluations? How stable is that difference across runs?
- Does increased GA crossover probability improve nominal coverage on new seeds? Is any apparent effect large relative to run-to-run variation?
- Is a solution with higher nominal coverage necessarily more robust to sensor failure? Use the GARR exact nominal and robust reference rows to investigate.
- Would a different path weighting scheme, a larger deployment budget or a different set of entry points alter algorithm rankings?
- What further experiment would most directly probe a limitation, given the available time?

## 5. Suggested 1,800-word planning allocation (including references)

| Component | Approx. words | Student work / question |
|---|---:|---|
| Abstract | 110 | What problem, algorithms, controlled comparison, findings and limitation? |
| Introduction / research background | 225 | Why is constrained sensor placement a suitable Natural Computing problem? |
| Methods | 385 | Formal graph, source/assumptions, binary encoding, coverage, BPSO/GA, baselines, evaluation budget |
| Experiments and results | 410 | Topologies, configurations, seeds, verification, tables/plots, what metrics were actually computed? |
| Discussion | 250 | Why do results differ, where did greedy win, and which conclusions are limited? |
| Conclusion | 90 | Answer the research question without overgeneralising |
| AI-use reflection | 125 | Your personal account of permitted preparation assistance and verification |
| Harvard references | 205 | Confirm exact bibliography formatting and sources used |
| **Total** | **1,800** | Reallocate after checking the template's actual word-count method |

The COMP1805 brief requires an AI-use reflection **before the references** (100–150 words); write it yourself. Do not copy AI-produced interpretation or prose into the assessed report. The abstract, captions and report must be supported by your own verified calculations and reading.

## 6. Evidence choices for a concise report

Prioritise no more than three or four main figures/tables in the report itself:

- Table: topology size, eligible sensor locations, `k`, feasible placements, paths (E07 manifest).
- Table: GA/BPSO/random mean ± SD, greedy and exact nominal coverage, plus objective evaluations (E07 summary).
- Figure: convergence or parameter sensitivity (E07 `mean_convergence.png`, E08 `E08-E_sensitivity.png`).
- Figure: GARR normal coverage versus one-failure worst-case coverage (E09 `coverage_robustness_tradeoff.png`).

Other figures belong in wiki evidence and the 3–5-minute demonstration video. Re-read every axis, error bar and figure caption before using it.

## 7. Coursework completion checklist

Review `results/E10_evidence_audit/coursework_checklist.csv` and update status yourself. Technical evidence exists, but weekly wiki entries, scientific arguments, verified Harvard citations, LaTeX presentation, video and your AI-use reflection still require your work. The coursework submission deadline in the provided brief is **23 November 2026 at 17:00 UK time**.
