#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$ROOT/../.." && pwd)"
cd "$REPO"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1
PY=/usr/bin/python3
BLENDER="${BLENDER:-blender}"
if [[ "$#" -eq 1 && "$1" == "--build-only" ]]; then
  nice -n 10 "$BLENDER" --background --python "$ROOT/tools/build_appearance.py"
  nice -n 10 "$BLENDER" --background --python "$ROOT/tools/build_appearance.py" -- --check
  exit 0
elif [[ "$#" -eq 1 && "$1" == "--min-check" ]]; then
  nice -n 10 "$BLENDER" --background --python "$ROOT/tools/build_appearance.py" -- --check
  nice -n 10 "$PY" "$ROOT/tools/verify_v1_appearance.py"
  exit 0
elif [[ "$#" -ne 0 ]]; then
  echo "Usage: $0 [--build-only | --min-check]" >&2
  exit 64
fi
nice -n 10 "$BLENDER" --background --python "$ROOT/tools/build_appearance.py" -- --check
nice -n 10 "$PY" "$ROOT/tools/verify_v1_appearance.py"
