#!/usr/bin/env bash
# Generate measurements, draw lightweight diagrams, then run all eight checks.
set -eo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
PY=/usr/bin/python3
if [ -n "$PYTHON" ]; then PY="$PYTHON"; fi
INPUT="$ROOT/../../../BMW-E92-original-Grok-handoff.zip"
if [ "$#" -gt 0 ]; then INPUT="$1"; fi
cd "$ROOT"
nice -n 15 bash run_report.sh "$INPUT"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 15 "$PY" tools/render_report.py "$INPUT"
exec bash accept_e92.sh --input "$INPUT"
