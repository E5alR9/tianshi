#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
DIR="$ROOT/candidates/bmw-e92-m3/m2-exterior"
OUT="$ROOT/local-m2"
RAW="/tmp/e92_m2_raw_rerun"

echo "[1/4] Building M2 near & far (single-threaded, nice -n 19)..."
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/build_m2.py" -- --output "$OUT"

echo "[2/4] Running opens/exports/constraints sanity check..."
python3 "$DIR/verify_m2.py" --dir "$OUT"

echo "[3/4] Rendering before (M1) vs after (M2) comparison images (12 samples, -t 1)..."
mkdir -p "$RAW"
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$ROOT/local-m1/near.blend" --out-dir "$RAW" --prefix m1_near --views front34 side rear34 --samples 12
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$OUT/near.blend" --out-dir "$RAW" --prefix m2_near --views front34 side rear34 --samples 12
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$ROOT/local-m1/far.blend" --out-dir "$RAW" --prefix m1_far --views front34 side --samples 12
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$OUT/far.blend" --out-dir "$RAW" --prefix m2_far --views front34 side --samples 12

echo "[4/4] Composing side-by-side comparison sheets..."
python3 "$DIR/compose_compare.py" --raw-dir "$RAW" --out-dir "$DIR/renders"
echo "Done. Private outputs in $OUT; comparison renders in $DIR/renders"
