#!/usr/bin/env bash
# Reproducible Bash setup for E01–E06 on Windows Git Bash / Linux / macOS.
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*)
    echo 'Platform: Windows Git Bash'
    if command -v py >/dev/null 2>&1; then
      py -3 -m venv .venv
    else
      python -m venv .venv
    fi
    # shellcheck disable=SC1091
    source .venv/Scripts/activate
    ;;
  *)
    echo 'Platform: Linux/macOS Bash'
    python3 -m venv .venv
    # shellcheck disable=SC1091
    source .venv/bin/activate
    ;;
esac

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/run_e01.py
python scripts/run_baselines.py
python scripts/run_bpso.py
python scripts/run_e05_budget_sweep.py
python scripts/run_ga.py
python scripts/run_e06_budget_sweep.py

printf '\nE01–E06 completed. See results/E01/, E02_random/, E03_degree/, E04_greedy/, E05_bpso/, E06_ga/, comparison/\n'
