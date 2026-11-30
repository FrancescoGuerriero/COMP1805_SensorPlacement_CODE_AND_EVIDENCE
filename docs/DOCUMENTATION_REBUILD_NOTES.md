# Documentation rebuild and provenance notes

**Source:** uploaded `docs.zip` on 23 November 2026, checked against `COMP1805_E25_COMPLETE_RESEARCH_PACKAGE.zip` in the same workspace.

- The uploaded folder contained **38 Markdown guides**. All have been preserved with their original bytes; no original prose has been silently replaced.
- The canonical E25 project archive contained **24 `docs/*.md` guides**, all of which matched byte-for-byte with the corresponding files in the uploaded docs ZIP. The uploaded folder also contained **14 additional guides** (mainly stage-specific START_HERE files, plus the legacy E23 variant). Those are retained.
- New: documentation home, E01 guide, experiment register, E23-variant explanation, verified graph catalogue, reproducibility runbook, file manifest and link checker.
- Images in `figures/` are **copies of original plots** from the canonical project ZIP; they are not regenerated or modified.
- The project ZIP remains the canonical code and results source. A docs-only ZIP does not contain `.venv`, `data/cicids2017` input CSVs, local model binaries or the complete report files.

### Version caution

`E23_Minimax_and_Failure_Prior_Sensitivity.md` is a historical supplementary variant and may refer to files/scripts present only in a previous local checkout. The E25 published project includes the **other** E23 scenario split; see [E23_COMPATIBILITY_AND_VARIANTS.md](E23_COMPATIBILITY_AND_VARIANTS.md).

### Integrity

`FILE_MANIFEST.csv` lists relative paths, SHA-256 values and byte lengths. The 38 originals were extracted unchanged, and all 24 guides shared with the canonical project archive match its exact content. Run `python docs/check_docs.py` to verify internal links and local file hashes; the script uses only the Python standard library.
