#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$ROOT/../.." && pwd)"
cd "$REPO"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=/usr/bin/python3
node "$ROOT/tools/extract.mjs" "$REPO" "$ROOT/extracted"
nice -n 10 "$PY" "$ROOT/tools/qa.py"
nice -n 10 "$PY" "$ROOT/tools/acceptance.py"
nice -n 10 "$PY" "$ROOT/tools/render.py"
timeout 300 nice -n 5 node "$ROOT/tools/game_test.cjs" > "$ROOT/extracted/game_test.log" 2>&1 || true
"$PY" "$ROOT/tools/report.py"
"$PY" - "$ROOT" <<'PY'
import json,sys
from pathlib import Path
p=Path(sys.argv[1])/'data'
a=json.loads((p/'acceptance.json').read_text())
g=json.loads((p/'game_test.json').read_text())
ok=(all(v['identical'] for v in a['rebuild'].values())
 and all(v['pass'] for v in a['format'].values())
 and all(v['tyreHitPoses']==0 and v['rotatingBodyHitPoses']==0 and v['caliperBodyHitPoses']==0 and v['caliperWheelHitPoses']==0 for v in a['sweepSummary'].values())
 and g['pass'] and a['scope']['pass_'])
print('P1 acceptance:', 'PASS' if ok else 'FAIL (see REPORT.md)')
sys.exit(0 if ok else 2)
PY
