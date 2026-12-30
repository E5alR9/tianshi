#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
BLENDER="/home/box/.local/bin/blender"
W="$(mktemp -d)"
trap 'rm -rf "$W"' EXIT

echo "== 1. Byte-identical rebuild from source (candidates/orbit-z-m1/car9_m1_near.bin) =="
PYTHONHASHSEED=0 "$BLENDER" -t 1 -b --python "$HERE/tools/build_m2.py" -- \
  "$REPO/candidates/orbit-z-m1/car9_m1_near.bin" \
  "$W/car9_m2_near.bin" \
  "$W/far9_m2_far.bin" \
  "-" >/dev/null 2>&1

cmp -s "$W/car9_m2_near.bin" "$HERE/car9_m2_near.bin" && echo "NEAR_REBUILD_IDENTICAL: PASS" || { echo "NEAR_REBUILD_IDENTICAL: FAIL"; exit 1; }
cmp -s "$W/far9_m2_far.bin"  "$HERE/far9_m2_far.bin"  && echo "FAR_REBUILD_IDENTICAL: PASS"  || { echo "FAR_REBUILD_IDENTICAL: FAIL"; exit 1; }
sha256sum "$HERE/car9_m2_near.bin" "$HERE/far9_m2_far.bin"

echo "== 2. Format + role 12 + GPT 5 pitfalls check =="
node "$HERE/tools/check_m2.mjs" \
  "$REPO/candidates/orbit-z-m1/car9_m1_near.bin" \
  "$HERE/car9_m2_near.bin" \
  "$REPO/candidates/orbit-z-m1/far9_m1_far.bin" \
  "$HERE/far9_m2_far.bin" > "$W/check_m2.json"
node -e "const j=require('$W/check_m2.json'); console.log('NEAR:', {verts:j.near.vertices.stored, headroom:j.near.vertices.uint16Headroom, tris:j.near.vertices.triangles, plate28:j.near.plate28.ok, role12:j.near.role12.byGroup, pass:j.near.pass}); console.log('FAR:', {verts:j.far.vertices.stored, headroom:j.far.vertices.uint16Headroom, tris:j.far.vertices.triangles, plate28:j.far.plate28.ok, role12:j.far.role12.byGroup, pass:j.far.pass});"

echo "== 8. Scope check (no .blend/.glb in public candidates/orbit-z-m2/) =="
if find "$HERE" -type f \( -name '*.blend' -o -name '*.glb' \) | grep -q .; then
  echo "PRIVATE_LEAK_FAIL"; exit 1
else
  echo "NO_PRIVATE_FILES_IN_PUBLIC: PASS"
fi
echo "branch: $(git -C "$REPO" branch --show-current)"
