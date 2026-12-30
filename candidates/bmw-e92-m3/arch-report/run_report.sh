#!/usr/bin/env bash
set -eo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
PY=/usr/bin/python3
if [ -n "$PYTHON" ]; then PY="$PYTHON"; fi
INPUT="$ROOT/../../../BMW-E92-original-Grok-handoff.zip"
if [ "$#" -gt 0 ]; then INPUT="$1"; fi
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$ROOT"
"$PY" tools/measure_e92.py --input "$INPUT"
"$PY" tools/write_report.py
echo "E92_REPORT_DONE"
