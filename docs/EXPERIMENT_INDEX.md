# Experiment register — E01–E25

A stage identifier describes research chronology, not the count of independent confirmed experiments. For precise figures, always inspect the linked CSV/JSON rather than treating a summary as raw evidence. Paths beginning `results/` are relative to the project root (`../`).

| Stage | Research focus | Documentation | Project evidence | Status/interpretation |
|---|---|---|---|---|
| E01 | Historical topology and simulated security scenario | [E01_Scenario_Construction_Guide.md](E01_Scenario_Construction_Guide.md) | `results/E01/scenario.json` | Scenario only; not optimisation |
| E02–E04 | Random, degree, greedy and exact baselines | [E02-E04_Experiment_Guide.md](E02-E04_Experiment_Guide.md) | `results/comparison/baseline_comparison.csv` | Distinguish deterministic and stochastic budgets |
| E05 | Binary PSO feature-mask-style placement on graph nodes | [E05_BPSO_Experiment_Guide.md](E05_BPSO_Experiment_Guide.md) | `results/E05_bpso/summary.json` | BPSO placement, not NIDS feature selection |
| E06 | Genetic-algorithm placement | [E06_Genetic_Algorithm_Experiment_Guide.md](E06_Genetic_Algorithm_Experiment_Guide.md) | `results/E06_ga/summary.json` | Compare objective evaluations |
| E07 | Larger topology and evaluation budget | [E07_Larger_Topology_Experiment_Guide.md](E07_Larger_Topology_Experiment_Guide.md) | `results/E07_budget400/summary.csv` | Historical topology, simulated routes |
| E08 | Hyperparameter sensitivity | [E08_Parameter_Sensitivity_Experiment_Guide.md](E08_Parameter_Sensitivity_Experiment_Guide.md) | `results/E08_parameter_sensitivity/summary.csv` | Exploratory selection |
| E09 | Independent-seed confirmation / single-sensor loss | [E09_Seed_Confirmation_and_Robustness_Guide.md](E09_Seed_Confirmation_and_Robustness_Guide.md) | `results/E09_seed_robustness/summary.csv` | Fixed scenarios; unseen seeds |
| E10 | Evidence audit | [E10_Evidence_Audit_and_Report_Plan.md](E10_Evidence_Audit_and_Report_Plan.md) | `results/E10_evidence_audit/audit_manifest.json` | Verification rather than new optimiser |
| E11 | Report, submission and reading preparation | [E11_Final_Report_Worksheet.md](E11_Final_Report_Worksheet.md) | `results/E11_submission_preflight/status.json` | User-owned submission checks |
| E12 | Flow-level empirical IDS experiment | [E12_Empirical_Validation_Protocol.md](E12_Empirical_Validation_Protocol.md) | `results/E12_empirical_ids/` | Authentic CSV results local only |
| E13 | Localhost TCP-overlay sensor observation | [E13_Measured_TCP_Overlay_Validation.md](E13_Measured_TCP_Overlay_Validation.md) | `results/E13_overlay_validation/` | Emulator not physical network |
| E14 | Unsupervised IDS threshold diagnostic | [E14_E15_Diagnostic_and_Sensitivity_Guide.md](E14_E15_Diagnostic_and_Sensitivity_Guide.md) | `results/E14_detector_diagnostic/` | Authentic flow evidence local only |
| E15 | Sensor-count and candidate-path sensitivity | [E14_E15_Diagnostic_and_Sensitivity_Guide.md](E14_E15_Diagnostic_and_Sensitivity_Guide.md) | `results/E15_scenario_stress/summary.csv` | 1,215 stochastic runs |
| E16 | Day-separated supervised IDS and relay replay | [E16_Supervised_Validation_and_Observed_Overlay.md](E16_Supervised_Validation_and_Observed_Overlay.md) | `results/E16_supervised_ids/` | Authentic trained model and CSVs local only |
| E17 | Post-run audit / label-level diagnostics | [E17_Postrun_Generalisation_and_Placement_Audit.md](E17_Postrun_Generalisation_and_Placement_Audit.md) | `results/E17_postrun_audit/` | Audit of previously observed Friday data |
| E18 | Same-seed statistical synthesis | [E18_Paired_Uncertainty_and_Final_Evidence_Guide.md](E18_Paired_Uncertainty_and_Final_Evidence_Guide.md) | `results/E18_paired_uncertainty/paired_comparisons.csv` | Exploratory paired bootstrap |
| E19 | Three-objective Pareto search / NSGA-II | [E19_Multiobjective_Pareto_Experiment_Guide.md](E19_Multiobjective_Pareto_Experiment_Guide.md) | `results/E19_multiobjective/summary.csv` | Exact Pareto oracle available |
| E20 | Link failures and adaptive route robustness | [E20_Link_Failure_and_Adaptive_Route_Robustness.md](E20_Link_Failure_and_Adaptive_Route_Robustness.md) | `results/E20_topology_disruption/summary.csv` | Non-partition disconnections excluded |
| E21 | Bridges, partitions and cascading failures | [E21_Bridge_Partition_and_Cascade_Methodology.md](E21_Bridge_Partition_and_Cascade_Methodology.md) | `results/E21_partition_cascades/summary.csv` | Disconnected original demand counts zero |
| E22 | Risk-aware placement before failures | [E22_Predeployment_Risk_Methodology.md](E22_Predeployment_Risk_Methodology.md) | `results/E22_predeployment_risk/summary.csv` | Six training / eight held-out scenarios |
| E23 | Worst-case and assumed failure-probability sensitivity | [E23_Minimax_and_Failure_Probability_Methodology.md](E23_Minimax_and_Failure_Probability_Methodology.md) | `results/E23_minimax_probability/summary.csv` | Two E23 variants: see compatibility note |
| E24 | Distributionally robust placement | [E24_Distributionally_Robust_Placement_Methodology.md](E24_Distributionally_Robust_Placement_Methodology.md) | `results/E24_distributionally_robust/summary.csv` | No universal benefit over cost-matched nominal |
| E25 | New-topology out-of-distribution validation | [E25_External_Topology_Generalisation_Methodology.md](E25_External_Topology_Generalisation_Methodology.md) | `results/E25_out_of_distribution/summary.csv` | NSFNET, CANARIE, JANET; mixed/negative robust result |

## Research domains

- **Baseline and optimiser quality:** E01–E09, E15 and E18 (GA, BPSO, greedy, random, exact; fair evaluation budgets; robustness).
- **Evidence integrity and delivery preparation:** E10–E11, E17–E18.
- **IDS and software overlay:** E12–E14 and E16–E17; distinct from placement objective values.
- **Pareto optimisation and disruptions:** E19–E21.
- **Pre-deployment risk / uncertainty / new graphs:** E22–E25.

### E23 double-version warning

`E23_Minimax_and_Failure_Probability_Methodology.md` describes the **canonical E23** in the distributed E25 package (6 development and 8 held-out events, 360 runs). `E23_Minimax_and_Failure_Prior_Sensitivity.md` describes a **legacy experimental branch** (8 development and 6 held-out events), historically present in the user's working tree. They should not be aggregated or cited as the same experiment. See [E23_COMPATIBILITY_AND_VARIANTS.md](E23_COMPATIBILITY_AND_VARIANTS.md).
