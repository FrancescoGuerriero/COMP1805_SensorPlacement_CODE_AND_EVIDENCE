# COMP1805 SensorPlacement — React research dashboard

A responsive **React + Vite** frontend for the archived E01–E25 experiments. It connects to a local FastAPI server using the existing Python optimisation algorithms; it does **not** replace or alter the original experiments.

## Windows / Git Bash setup

From the **repository root**, in terminal 1:

```bash
source .venv/Scripts/activate
python -m pip install -r api/requirements.txt
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
```

In a separate VS Code terminal (terminal 2):

```bash
cd frontend
npm install
npm run dev
```

Open **http://127.0.0.1:5173/** in your browser. Requires Node.js 20+ and Python 3.10+. The frontend proxies `/api` to `http://127.0.0.1:8000`. No original CIC-IDS2017 CSV download is required to browse saved evidence.

## Build and verify

```bash
# Terminal 1, repository root
python api/check_api.py
python -m pytest -q

# Terminal 2, frontend directory
npm run build
```

A production build creates `frontend/dist/`, which is ignored by Git. This project is designed for **local research demonstration**, not a publicly exposed unrestricted computation API.

## Dashboard pages

1. **Overview:** real saved evidence counts, research scope and archived figures.
2. **Topology explorer:** selectable Internet Topology Zoo-derived graph structures; click nodes to inspect.
3. **Placement laboratory:** single-entry/single-target scenario builder; GA, BPSO, greedy, degree, random search and exact enumeration where feasible. Choose sensor budget, evaluation count, swarm/population and seed.
4. **Experiment explorer:** original E16, E19, E23, E24 and E25 CSV summaries and PNG figures.
5. **Robustness & OOD:** E25 held-out coverage and E19 exact-front hypervolume comparisons.
6. **IDS evidence:** E16 day-separated classifier metrics (separate from path observability).
7. **Validity & methods:** limitations and future E26–E28 proposal, not reported as implemented.

### Reproducibility and safeguards

- The API's topology selector is an allowlist built from `data/topologies/*.json`, not an arbitrary file path.
- Live runs have bounded evaluation budgets, population sizes and topology sizes.
- New runs are labelled `new_simulation`. Archived CSV rows are labelled `archived`.
- No simulation is described as empirical intrusion-detection recall.
- Existing `src/`, `scripts/`, `results/` and `tests/` remain unchanged.
- This frontend does not write into saved experiment results.
- The original CIC-IDS2017 labelled CSV files and archives are excluded from public Git.
