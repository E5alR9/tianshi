#!/usr/bin/env bash
# Usage: bash run_fixes.sh [handoff.zip or extracted directory]
set -eo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
PY=/usr/bin/python3
if [ -n "$PYTHON" ]; then PY="$PYTHON"; fi
INPUT="$ROOT/../../../BMW-E92-original-Grok-handoff.zip"
if [ "$#" -gt 0 ]; then INPUT="$1"; fi
LOCAL="$ROOT/../../../local-fixed"
export PYTHONDONTWRITEBYTECODE=1
cd "$ROOT"
nice -n 15 "$PY" fix_degenerate.py --input "$INPUT" --output "$LOCAL/intermediate" --counts "$ROOT/counts-degenerate.json"
nice -n 15 "$PY" fix_plate.py --input "$LOCAL/intermediate" --output "$LOCAL/final" --counts "$ROOT/counts-plate.json"
nice -n 15 "$PY" summarize.py --input "$INPUT" --intermediate "$LOCAL/intermediate" --final "$LOCAL/final"
