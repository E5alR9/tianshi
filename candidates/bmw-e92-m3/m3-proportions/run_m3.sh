#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
DIR="$ROOT/candidates/bmw-e92-m3/m3-proportions"
OUT="$ROOT/local-m3"
RAW="/tmp/e92_m3_raw_rerun"

echo "[1/4] Building M3 near & far (single-threaded, nice -n 19)..."
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/build_m3.py" -- --output "$OUT"

echo "[2/4] Running opens/exports/dimensions/constraints sanity check..."
python3 "$DIR/verify_m3.py" --dir "$OUT"

echo "[3/4] Rendering before (M2) vs after (M3) comparison images (12 samples, -t 1)..."
mkdir -p "$RAW"
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$ROOT/local-m2/near.blend" --out-dir "$RAW" --prefix m2_near --views front34 side rear34 --samples 12
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$OUT/near.blend" --out-dir "$RAW" --prefix m3_near --views front34 side rear34 ortho_side --samples 12
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$ROOT/local-m2/far.blend" --out-dir "$RAW" --prefix m2_far --views front34 side --samples 12
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$OUT/far.blend" --out-dir "$RAW" --prefix m3_far --views front34 side --samples 12

echo "[4/4] Composing side-by-side comparison sheets + blueprint overlay..."
BP="$ROOT/.local-handoff/references/drawing_side.png"
if [ -f "$BP" ]; then
  python3 "$DIR/compose_compare.py" --raw-dir "$RAW" --out-dir "$DIR/renders" --blueprint "$BP"
else
  python3 "$DIR/compose_compare.py" --raw-dir "$RAW" --out-dir "$DIR/renders"
fi
echo "Done. Private outputs in $OUT; comparison renders in $DIR/renders"
