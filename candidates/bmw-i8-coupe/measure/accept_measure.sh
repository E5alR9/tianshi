#!/usr/bin/env bash
# Reproduce the BMW i8 measurement stage in a separate output directory.
# Usage: bash candidates/bmw-i8-coupe/measure/accept_measure.sh [output_dir]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
SRC_DIR="${SRC_DIR:-/workspace/tianshi/private-handoff/bmw-i8-coupe/v1-source}"
OUT="${1:-}"
if [ -z "$OUT" ]; then OUT="$ROOT/accept-out"; fi
mkdir -p "$OUT/data"
OUT="$(cd "$OUT" && pwd)"
if [ "$OUT" = "$ROOT" ]; then echo "Use a separate output directory" >&2; exit 2; fi
PY=python3
if [ -x /usr/bin/python3 ]; then PY=/usr/bin/python3; fi
BLENDER=blender
if ! command -v "$BLENDER" >/dev/null 2>&1; then BLENDER=/home/box/.local/bin/blender; fi
export PYTHONDONTWRITEBYTECODE=1
echo measure > "$OUT/progress.txt"
nice -n 5 "$PY" "$ROOT/tools/measure.py" --source "$SRC_DIR" --out "$OUT/data" --fresh > "$OUT/measure.log"
nice -n 5 "$PY" "$ROOT/tools/propose.py" --out "$OUT/data" > "$OUT/propose.log"
echo convert > "$OUT/progress.txt"
"$PY" "$ROOT/tools/convert.py" --source "$SRC_DIR" --out "$OUT/engine"
echo mechanical > "$OUT/progress.txt"
nice -n 5 "$BLENDER" -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
  --python "$ROOT/tools/mechanical.py" -- "$SRC_DIR" "$OUT/data" > "$OUT/mechanical.log" 2>&1
echo verify > "$OUT/progress.txt"
nice -n 5 "$PY" "$ROOT/tools/verify.py" --source "$SRC_DIR" --data "$OUT/data" \
  --engine "$OUT/engine" --reference-data "$ROOT/data"
cmp "$ROOT/data/mechanical.json" "$OUT/data/mechanical.json"
"$PY" "$ROOT/tools/draw.py" --source "$SRC_DIR" --data "$OUT/data" --out "$OUT/renders"
echo done > "$OUT/progress.txt"
echo "ACCEPT MEASUREMENT BASELINE PASS (final vehicle acceptance remains separate)"
