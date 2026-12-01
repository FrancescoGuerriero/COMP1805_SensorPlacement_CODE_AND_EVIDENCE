# E17: Post-run generalisation and sensor-placement evidence audit

**This is a research-supporting diagnostic, not a new optimiser or independent test.** E16 has already used Friday data once. E17 must not modify the Random Forest, choose a new alert threshold from Friday labels, or imply access to real AARNet/GÉANT/GARR traffic.

## Verification before analysis

The script first invokes all three existing E16 evidence verifiers: day-separated model, Monday/Friday Isolation Forest comparator, and TCP-emulator receipts. Any missing, modified, or inconsistent evidence fails closed; E17 never writes a manifest that says PASS when the evidence is absent.

## What E17 calculates

1. **Thursday versus Friday:** records recall, FPR, precision, F1, prevalence and ROC-AUC. Thursday contains different attack categories and benign/attack proportions from Friday; the substantial change in reported precision and recall should not be presented as a reproducible gain between time periods.
2. **Per original CIC label (optional):** reloads only a locally generated trusted E16 Random Forest and re-scores all Thursday/Friday rows without fitting or changing its threshold. It reconciles counts to the existing day-level confusion matrices. Attack-label detection rates are *recall for that label*, not multiclass precision. The BENIGN entry is false-positive rate.
3. **Paired comparisons of deployed virtual sensors:** the identical 100 sampled malicious flow IDs follow fixed synthetic routes across each placement. Differences between GA, BPSO, random and greedy are assessed using paired binary detection outcomes; the generated intervals are *within-sample bootstrap intervals*, not independent confirmation or network-generalisation confidence intervals. One set of synthetic routes and one sample is insufficient for population-level claims.
4. **Detection vs placement:** the fraction of malicious flows observed, the fraction detected conditional on a sensor observation, the fraction missed because of routing, and the fraction observed but missed by the classifier are tabulated separately.
5. **Frozen model comparison:** the same complete Friday original data are used for the Random Forest and Isolation Forest; however, they have different training regimes (supervised Tuesday+Wednesday vs unsupervised Monday), so the difference does not isolate the effect of supervision alone.

## Run from the same existing Git Bash project

```bash
python scripts/run_e17_postrun_audit.py --class-breakdown
```

The class breakdown requires a single additional local scoring pass on both original Thursday and Friday CSVs. To check just the already-produced E16 summaries and paired placements without rescoring the raw dataset, omit `--class-breakdown`.

Output: `results/E17_postrun_audit/` (CSV figures, audit manifest, and plot). Do **not** delete or regenerate E16 results while completing E17.

## Review questions for the student's own critical analysis

- Which Thursday and Friday attack labels were hardest to detect? Did any label have almost zero recall despite a strong aggregate Friday ROC-AUC?
- Which difference is due to class prevalence, and which is due to sensitivity to different attack families?
- Is a GA/random gap in the overlay explained by more *visible* malicious flows, or better classification of visible flows? Was the detector itself unchanged?
- What happens if the entry/target selection or routes differ? A new network scenario must be held out to support generalisation claims.
- Why can greedy equal or exceed GA/BPSO in these small coverage instances despite being deterministic?

## Scope and limitations

The principal COMP1805 contribution is **cost-constrained sensor placement using GA/BPSO**, not development of a universal production IDS. The E16/E17 tests use extracted CIC-IDS2017 flow features carried through a localhost TCP overlay with synthetic source-to-target routing. They are not packet replay or physical deployment on the original historical network operators. In the assessed report, distinguish software tests, statistical diagnostics, real labelled flow classification, and genuine field validation.
