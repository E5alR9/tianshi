#!/usr/bin/env bash
# Reproduce measurement baseline; does not rebuild or modify model geometry.
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=/usr/bin/python3
exec nice -n 15 "$PY" -u tools/accept_baseline.py "$@"
