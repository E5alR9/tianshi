#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
DIR="$ROOT/candidates/bmw-e92-m3/m5-front-look"
OUT="$ROOT/local-m5"
RAW="/tmp/e92_m5_raw_rerun"

echo "[1/4] Building M5 near & far (single-threaded, nice -n 19)..."
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/build_m5.py" -- --output "$OUT"

echo "[2/4] Running opens/exports/dimensions/radii sanity check..."
python3 "$DIR/verify_m5.py" --dir "$OUT"

echo "[3/4] Rendering before (M4) vs after (M5) comparison images (12 samples, -t 1)..."
mkdir -p "$RAW"
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$ROOT/local-m4/near.blend" --out-dir "$RAW" --prefix m4_near --views front34 side rear34 --samples 12
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$OUT/near.blend" --out-dir "$RAW" --prefix m5_near --views front34 side rear34 front_low34 ortho_side --samples 12
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$ROOT/local-m4/far.blend" --out-dir "$RAW" --prefix m4_far --views front34 side --samples 12
nice -n 19 blender -b -t 1 --factory-startup --python-exit-code 1 \
  --python "$DIR/render_compare.py" -- --blend "$OUT/far.blend" --out-dir "$RAW" --prefix m5_far --views front34 side --samples 12

echo "[4/4] Composing side-by-side comparison sheets + blueprint overlay..."
BP="$ROOT/.local-handoff/references/drawing_side.png"
OEM="$ROOT/.local-handoff/references/P0039869.jpg"
ARGS=(--raw-dir "$RAW" --out-dir "$DIR/renders")
[ -f "$BP" ] && ARGS+=(--blueprint "$BP")
[ -f "$OEM" ] && ARGS+=(--oem-front "$OEM" --local-oem-out "$OUT/compare_oem_front34.png")
python3 "$DIR/compose_compare.py" "${ARGS[@]}"
echo "Done. Private outputs in $OUT; comparison renders in $DIR/renders"
