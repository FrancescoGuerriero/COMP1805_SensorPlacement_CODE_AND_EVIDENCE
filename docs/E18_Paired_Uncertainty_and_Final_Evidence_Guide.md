# E18 — Exploratory paired uncertainty and final-evidence verification

## Scope

Source: `results/E15_scenario_stress/` (`runs.csv`, `summary.csv`, `deterministic_references.csv`, `manifest.json`). The script verifies 27 scenario groups, three stochastic algorithms, 15 common seeds per algorithm, 100 objective-function evaluations per stochastic run, and all reported E15 summary means.

E18 generates **no new placements or attack-detection measurements**. It creates 216 comparisons (27 scenario configurations × two metrics × four comparisons), where the metrics are original weighted coverage and stress-path weighted coverage. The algorithms are GA, BPSO, random search and the deterministic greedy reference.

## Statistical estimand

For each network × sensor budget × candidate-path cap and each recorded seed *s*:

\[d_s = C(A_s)-C(B_s).\]

For greedy, \(C(B_s)\) is the **same deterministic greedy score** for every seed; do not describe that as independently repeated greedy runs.

The reported mean difference is \(\overline{d}\). The interval is the 2.5th–97.5th percentile of **4,000 bootstrap resamples of paired seeds**, using a fixed random seed to make the calculation repeatable. Both members of a seed pair are always resampled together. These intervals characterise sampling variability across algorithm random seeds *conditional on one fixed, simulated network scenario*.

**Limitations:** Only 15 seeds per configuration; all parameters and networks are pre-explored; 216 contrasts are investigated; intervals are not adjusted for multiple comparisons. They are **exploratory uncertainty intervals, not proof of generalisation or a multiple-testing-corrected significance result**. Common numeric seeds do not imply identical stochastic trajectories between different algorithms.

## Selected two-sensor, 12-path contrasts

| Network | GA minus BPSO | GA minus random | GA minus greedy |
|---|---:|---:|---:|
| AARNet | +0.06 pp | +0.00 pp | −0.05 pp |
| GÉANT 2012 | +0.65 pp | +7.35 pp | −8.07 pp |
| GARR 2012 | +1.74 pp | +7.97 pp | −4.14 pp |

Read `two_sensor_case_studies.csv` for exact means, paired intervals and seed-level win/tie/loss counts. The traceable source file hashes appear in `manifest.json`.

For GARR, GA minus random has a 95% exploratory interval of approximately +4.82 to +11.04 percentage points. For GÉANT, the analogous interval is approximately −1.44 to +15.50 points. Both GA minus BPSO intervals contain zero. In both networks, greedy obtains higher coverage at the stated instance, and greedy has a different objective-evaluation cost (recorded explicitly in the CSV); this is not a fixed-budget speed comparison.

## Interpretation boundaries

- The Internet Topology Zoo graph connections come from historical network topology data. Entry points, targets, routes and path importance weights in this project are constructed simulation assumptions.
- A richer route-set score is a *scenario sensitivity calculation*, not independent network traffic evidence. Its denominator/weights may differ from the original coverage score.
- Observed E13/E16 sensor traffic comes from a software overlay carrying CIC-IDS2017 **feature records**; it is not packet capture on the historic provider networks.
- Classifier quality, topology coverage and field attack detection are distinct quantities; do not substitute one metric for another.
- No actual E17 per-attack-family/Friday result is included here. Run `python scripts/run_e17_postrun_audit.py --class-breakdown` on the existing Windows project where genuine E16 artefacts reside.

## Scientific-argument questions for your own report

1. Why does greedy dominate at k=2 for GÉANT/GARR, despite GA sometimes outperforming random search?
2. What can fifteen independent seeds reveal about algorithm variability, and what can they not reveal about unseen network structures?
3. How does the solution budget (100 evaluations) compare with greedy's total objective evaluations? Which costs and assumptions are omitted?
4. Does the independently evaluated 16-path stress score challenge the robustness of the chosen placements, or only alter the synthetic path weighting?
5. How should E16's higher Friday recall but weak Thursday generalisation affect the practical relevance of sensor placement?

## Source citation map

- `results/E15_scenario_stress/runs.csv`: all stochastic placement scores and seeds.
- `results/E15_scenario_stress/deterministic_references.csv`: greedy and enumerated exact reference values and objective evaluation counts.
- `results/E15_scenario_stress/manifest.json`: topology, sensor budget, path-count and seed settings.
- `results/E18_paired_uncertainty/paired_comparisons.csv`: new exploratory paired estimates.
- `results/E18_paired_uncertainty/manifest.json`: source hashes, analysis parameters, limitations.
- `results/E16_supervised_ids/` and `results/E17_postrun_audit/`: only available once generated locally from the actual CIC-IDS2017 CSV files.

Do not write a final assessed text by simply copying this methods note. Cross-check source data and follow the coursework assessment's AI-use rules.
