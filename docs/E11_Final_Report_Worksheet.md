# E11 — COMP1805 report planning worksheet (NOT assessed report text)

**Submission deadline (from brief):** Monday 23 November 2026, 17:00 UK local time. The supplied brief specifies an approximately **1,800-word report INCLUDING references** and a separately requested **100–150-word AI-use reflection before references**. Check whether Moodle clarifies counting conventions before submission.

**AI restriction:** The module permits AI for learning support, brainstorming, clarification, feedback and planning, but the assessed analysis, arguments, calculations, interpretation and final prose must be your own. **Do not submit these prompts or automatically generated interpretations as your report.**

The supplied `coursework_template(1).pdf` is an *illustrative PDF*, not the editable LaTeX `main.tex` and `ref.bib` files. Transfer your own content into the actual LaTeX source template obtained from Moodle. Do not replace the official source template with this worksheet.

## Proposed 1,800-word allocation

| Section | Words | Your task |
|---|---:|---|
| Abstract | 105 | Write 4–6 concise sentences in your own words: objective, approach, design, evidence and limitation |
| Introduction | 220 | Explain problem, research background, relevant citations and bounded question |
| Methods | 370 | Describe topology provenance, simulated security assumptions, binary encoding, weighted coverage, constraints, GA, BPSO, greedy and equal evaluation accounting |
| Experiments | 400 | Document networks, paths, budgets, 30-run protocol, parameters, baselines, verified result tables and what was actually measured |
| Discussion | 260 | Test explanations against evidence; greedy comparator, stochastic variance, discovery-vs-confirmation, simulated realism, robustness trade-off |
| Conclusion | 90 | State *only* what results support, including limits of generality |
| AI-use reflection | 125 | Personal, truthful 100–150-word account: tools, learning support, editing, verification |
| Harvard references | 230 | Only sources actually read and cited; verify exact author and venue metadata |
| **TOTAL** | **1,800** | Recount once the actual LaTeX PDF is compiled |

## Paper section prompts and source evidence

### Abstract — 105 words

- Precisely what is optimised, and what is held fixed?
- What are the candidate algorithms and main strong baseline?
- What can be stated without implying measured real-world intrusion detection?

### Introduction — 220 words

- Why is budgeted sensor placement a discrete optimisation problem?
- What is distinctive about graph-sensor placement versus COMP1818 classification-based feature selection?
- What do Noel & Jajodia and Wagner et al. model, and how does our simplified model differ?
- Which assumption is the strongest threat to generalising these findings?

### Methods — 370 words

- Draw your own distinction between source topology edges and simulated entries, assets, attack paths and weights; cite `ATTRIBUTION.md` and `results/E07_larger_topologies/manifest.json`.
- Explain graph `G=(V,E)`, eligible sensor set, binary placement, budget `k`, weighted coverage, and why the objective is monotone under non-negative path weights.
- Explain the BPSO sigmoid/velocity and GA selection/crossover/mutation plus fixed-`k` repair. Verify against `src/sensorplacement/bpso.py`, `ga.py` and `scenario.py`.
- Which evaluations count towards the stochastic budget? Note GA elite score reuse and the non-equivalence between fixed-budget stochastic comparison and the greedy/oracle's work.

### Experiments — 400 words

- Three historical Topology Zoo graphs, one hypothetical path scenario per network, 30 seeds per setting, and 100 fitness evaluations per stochastic run in core E07/E09.
- Use `report/E11_Verified_Evidence_Table.md` and the original CSV files to check every figure; retain **mean and sample SD** rather than cherry-picking one run.
- Separate E08 exploratory tuning from E09 confirmation on new *seeds* (not new graphs).
- State exact assumptions: first 8 shortest simple paths per entry-target pair and within-pair path weighting.

### Discussion — 260 words

- Why might random/GA/BPSO be close on small constrained search spaces?
- What evidence is there that greedy matched exact optimum on these *specific* networks? Do not imply a universal theorem that greedy is always optimal.
- Where are the GA–BPSO differences large relative to standard deviations?
- Examine why the E08 high-crossover effect did not consistently persist in E09.
- Challenge the limitations of shortest-path enumeration, topology date, fixed deployments and zero empirical detection probabilities.
- Which competing objective is exposed by the GARR single-sensor-failure experiment?

### Conclusion — 90 words

- Explicitly answer the stated question with bounded claims; identify one credible limitation and one justified future experiment.

### AI-use reflection — 100–150 words (write yourself)

Use these **questions only**: Which tools did you actually use? For what permitted preparation tasks? How did you verify numerical results, primary papers and outputs? What changed through your own understanding? Which generated suggestions did you reject or correct?

### References — approx. 230 words

Read the publication records listed in `docs/E11_Reading_Verification_Matrix.md`; include only those you actually use. Use Harvard in the official `ref.bib` workflow, checking the final rendered bibliography.

## Suggested report evidence (limit to approximately two tables + two figures)

1. **Table 1 — experimental topology/constraint configuration**: E07 `summary.csv` and `manifest.json`.
2. **Table 2 — coverage and uncertainty comparison**: E07 `summary.csv`; include greedy evaluations in a separate column, and clarify fixed-budget differences.
3. **Figure 1 — convergence/sensitivity**: `results/E07_larger_topologies/mean_convergence.png` *or* `results/E08_parameter_sensitivity/E08-E_sensitivity.png`.
4. **Figure 2 — nominal vs failure coverage**: `results/E09_seed_robustness/coverage_robustness_tradeoff.png`.

Do not automatically insert these in the report; evaluate scale, axis labels, accessibility, legibility, word budget and empirical relevance.
