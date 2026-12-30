#!/usr/bin/env bash
# Audit-only rerun: extract delivered meshes, measure, and render. No editable source rebuild is available.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$ROOT/../.." && pwd)"
PY="${PYTHON:-/usr/bin/python3}"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$REPO/audit" "$ROOT/data" "$ROOT/renders"
node "$ROOT/tools/extract.mjs" "$REPO" "$TMP/ta"
KAIRO_COMPARE_S6=1 node "$ROOT/tools/extract.mjs" "$REPO" "$TMP/s6"
cp "$TMP/ta/extract.json" "$ROOT/data/extract.json"
"$PY" "$ROOT/tools/format_check.py" "$TMP/s6" "$TMP/s6-check" >/dev/null
"$PY" - "$TMP" "$ROOT" <<'PY'
import json,sys
from pathlib import Path
t,r=map(Path,sys.argv[1:])
d=json.loads((t/'s6/extract.json').read_text())
f=json.loads((t/'s6-check/format.json').read_text())
d['format']={l:{k:v for k,v in f[l].items() if k not in ('groups','roles')} for l in ('near','far')}
(r/'data/comparison_s6.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
PY
"$PY" "$ROOT/tools/format_check.py" "$TMP/ta" "$ROOT/data" > "$REPO/audit/format.log"
"$PY" "$ROOT/tools/components.py" "$TMP/ta" "$ROOT/data"
"$PY" "$ROOT/tools/role12.py" "$TMP/ta" "$ROOT/data"
"$PY" "$ROOT/tools/travel.py" "$ROOT/data"
"$PY" "$ROOT/tools/sweep.py" "$TMP/ta" "$ROOT/data"
"$PY" "$ROOT/tools/arches.py" "$TMP/ta" "$ROOT/data" "$TMP/s6" > "$REPO/audit/arches.log"
"$PY" "$ROOT/tools/summary.py" "$ROOT/data"
"$PY" "$ROOT/tools/derived.py" "$ROOT/data"
"$PY" "$ROOT/tools/render.py" "$TMP/ta" "$ROOT/renders" --compare "$TMP/s6/near.bin"
cp "$ROOT"/renders/*.png "$REPO/audit/"
if [ "${1:-}" = "--game" ]; then
 timeout 180 node "$ROOT/tools/game_test.cjs" > "$REPO/audit/game_test.log"
 for v in front side rear; do cp "$REPO/audit/ingame_$v.png" "$ROOT/renders/"; done
fi
if [ "${1:-}" = "--calipers" ] || [ "${1:-}" = "--game" ]; then
 timeout 360 node "$ROOT/tools/caliper_game_test.cjs" > "$REPO/audit/caliper_game_test.log"
 for v in near_original near_blue near_blue_spin90 far_original far_blue far_blue_spin90; do
  cp "$REPO/audit/ingame_calipers_$v.png" "$ROOT/renders/"
 done
fi
