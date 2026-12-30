#!/usr/bin/env bash
# Re-runnable build + minimal checks + optional before/after renders for E92 M3 Cosmetic Milestone 1.
# Usage: bash run_m1.sh [input_dir] [--render]
set -eo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$ROOT/../../.." && pwd)"
INPUT="$REPO/.local-handoff/input"
RENDER=0
for arg in "$@"; do
  if [ "$arg" = "--render" ]; then RENDER=1; else INPUT="$arg"; fi
done
OUT="$REPO/local-m1"
PY="${PYTHON:-/usr/bin/python3}"
export PYTHONDONTWRITEBYTECODE=1

nice -n 15 blender -b --factory-startup --python-exit-code 1 --python "$ROOT/build_m1.py" -- --input "$INPUT" --output "$OUT"
nice -n 15 "$PY" "$ROOT/verify_m1.py" --orig "$INPUT" --out "$OUT" --repo "$REPO" --report "$ROOT/checks.json"

if [ "$RENDER" -eq 1 ]; then
  TMP="$OUT/render-tmp"
  nice -n 15 blender -b --factory-startup --python-exit-code 1 --python "$ROOT/render_compare.py" -- --before "$INPUT" --after "$OUT" --tmp "$TMP"
  nice -n 15 "$PY" "$ROOT/compose_compare.py" "$TMP" "$ROOT/renders"
fi
