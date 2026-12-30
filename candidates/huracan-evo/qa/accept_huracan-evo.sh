#!/usr/bin/env bash
# Minimal milestone check for Huracan EVO v1-appearance (candidates/huracan-evo/mesh).
# Rebuilds from source via Blender, compares SHA256, checks format item 2, role 12, 5 GPT pitfalls, scope item 8.
# Usage: bash candidates/huracan-evo/qa/accept_huracan-evo.sh [out_dir]
# Optional: SKIP_REBUILD=1 skips Blender rebuild and validates existing mesh/ files directly.
set -uo pipefail
export PYTHONDONTWRITEBYTECODE=1
QA="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$QA/../../.." && pwd)"
CAND="$QA/.."
PY=/usr/bin/python3
if [ "$#" -ge 1 ]; then
  mkdir -p "$1"; OUT="$(cd "$1" && pwd)"
else
  OUT="$(mktemp -d)"; trap 'rm -rf "$OUT"' EXIT
fi
fail=0
echo "branch: $(git -C "$REPO" rev-parse --abbrev-ref HEAD)  HEAD: $(git -C "$REPO" rev-parse --short HEAD)"

if [ "${SKIP_REBUILD:-0}" != "1" ]; then
  echo '== [1] rebuild via Blender and verify deterministic SHA256 =='
  before_near=$(sha256sum "$CAND/mesh/car13-near.bin" | cut -d' ' -f1)
  before_far=$(sha256sum "$CAND/mesh/far13-far.bin" | cut -d' ' -f1)
  /home/box/.local/bin/blender --background --threads 4 --python "$CAND/tools/build_huracan_evo_v2.py" > "$OUT/blender_rebuild.log" 2>&1 || fail=1
  after_near=$(sha256sum "$CAND/mesh/car13-near.bin" | cut -d' ' -f1)
  after_far=$(sha256sum "$CAND/mesh/far13-far.bin" | cut -d' ' -f1)
  if [ "$before_near" = "$after_near" ]; then echo "IDENTICAL car13-near.bin $after_near"; else echo "DIFF car13-near.bin $before_near vs $after_near"; fail=1; fi
  if [ "$before_far" = "$after_far" ]; then echo "IDENTICAL far13-far.bin $after_far"; else echo "DIFF far13-far.bin $before_far vs $after_far"; fail=1; fi
fi

$PY "$QA/tools/minimal_check.py" --out "$OUT" || fail=1
echo 'Not checked here: wheel sweeps, collision physics, LOD performance (Dot).'
if [ "$fail" -eq 0 ]; then echo 'ACCEPT PASS'; else echo 'ACCEPT FAIL'; fi
exit "$fail"
