#!/usr/bin/env bash
# Minimal milestone check for the corrected Huracan EVO meshes in candidates/huracan-evo/mesh.
# Rebuilds twice, opens and exports the delivered files, checks format, role 12 and change scope.
# No wheel sweeps or rendering. Legacy sweep scripts remain in tools/ and legacy/.
# Usage: bash candidates/huracan-evo/qa/accept_huracan-evo.sh [out_dir]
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

echo '== [1] rebuild from source, compare SHA256 =='
node "$QA/tools/extract_huracan.mjs" "$REPO" "$OUT/source" > "$OUT/extract.log" || fail=1
$PY "$CAND/mesh/fix_hub_normals.py" "$OUT/run1" > "$OUT/run1.log" || fail=1
$PY "$CAND/mesh/fix_hub_normals.py" "$OUT/run2" > "$OUT/run2.log" || fail=1
for f in car13-near.bin far13-far.bin; do
  if cmp -s "$OUT/source/$f" "$QA/meshes/$f"; then echo "SOURCE IDENTICAL $f"; else echo "SOURCE DIFFERENT $f"; fail=1; fi
  a=$(sha256sum "$OUT/run1/$f" 2>/dev/null | cut -d' ' -f1)
  b=$(sha256sum "$OUT/run2/$f" 2>/dev/null | cut -d' ' -f1)
  d=$(sha256sum "$CAND/mesh/$f" 2>/dev/null | cut -d' ' -f1)
  if [ -n "$a" ] && [ "$a" = "$b" ] && [ "$a" = "$d" ]; then
    echo "IDENTICAL $f $d"
  else
    echo "DIFFERENT $f run1=$a run2=$b delivered=$d"; fail=1
  fi
done

$PY "$QA/tools/minimal_check.py" --out "$OUT" || fail=1
echo 'Not checked here: wheel sweeps, collision physics, LOD performance (Dot); in-game appearance screenshots.'
if [ "$fail" -eq 0 ]; then echo 'ACCEPT PASS'; else echo 'ACCEPT FAIL'; fi
exit "$fail"
