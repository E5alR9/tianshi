#!/usr/bin/env bash
set -eo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
PY=/usr/bin/python3
if [ -n "$PYTHON" ]; then PY="$PYTHON"; fi
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
exec nice -n 15 "$PY" "$ROOT/tools/acceptance.py" "$@"
