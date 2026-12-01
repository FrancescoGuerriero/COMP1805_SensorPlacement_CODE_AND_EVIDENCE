# E25 and E23 compatibility — start here

The E25 full project includes earlier E01–E24 source and results, new Topology Zoo graphs, E23 legacy keyword audit compatibility, E25 source, exact training references, synthetic OOD test results, plots, a separate comprehensive technical dossier, a LaTeX report draft, a video script and a wiki entry. It intentionally omits source CIC-IDS2017 flow CSVs and E16 trained model files, which remain on the local Windows machine.

**Important:** The course specification permits generative AI for preparation only and requires student-authored substantive assessed work. The generated drafts are structured study/editorial aids and must be critically reviewed, rewritten and verified before any assessed submission.

## Git Bash (Windows/VS Code)

```bash
cd ~/CourseWorks/COMP1805/COMP1805_SensorPlacement
# Back up/commit local files before an archive overwrite; unzip does NOT delete old files.
unzip -o ~/Downloads/COMP1805_E25_COMPLETE_RESEARCH_PACKAGE.zip -d .
source .venv/Scripts/activate
python -m pytest -q
python scripts/run_e23_evidence_check.py
python scripts/run_e25_evidence_check.py
```

If a legacy E23 test remains locally, the E23 audit now accepts `audit(output_root=...)` with explicit legacy structural-ledger checks. There is no need to delete the previous file to hide the conflict; it will be checked against its own legacy format.

The E25 experiment is at `results/E25_out_of_distribution/`. The long-form technical dossier and Word/PDF versions are in `report/`, the LaTeX source is in `report/latex/`, and the video/wiki materials are in `video/` and `wiki/`.
