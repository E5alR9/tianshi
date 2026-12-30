#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$ROOT"
echo "=== BMW M8 Competition F92 Stage-2 Minimal Verification ==="
for f in   candidates/bmw-m8-f92/stage2/cinema-m8-stage2.bin   candidates/bmw-m8-f92/stage2/near-m8-stage2.bin   candidates/bmw-m8-f92/stage2/far-m8-stage2.bin   candidates/bmw-m8-f92/stage2/parts.json   candidates/bmw-m8-f92/stage2/REPORT_STAGE2.md   candidates/bmw-m8-f92/stage2/renders/compare_before_after_4view.png   candidates/bmw-m8-f92/stage2/renders/ortho_dimensions_4view.png; do
  test -s "$f" || { echo "MISSING: $f"; exit 1; }
done
# .blend/.glb are private (source licence unclear); kept outside git.
M8_PRIVATE="${M8_PRIVATE:-/workspace/tianshi/private-handoff/bmw-m8-f92/stage2}"
export M8_PRIVATE
( cd "$M8_PRIVATE" && sha256sum -c SHA256SUMS ) || { echo "MISSING/BAD private .blend/.glb in $M8_PRIVATE"; exit 1; }
blender -b --python-exit-code 1 --python candidates/bmw-m8-f92/stage2/check_stage2.py
echo "=== PASS: Stage-2 minimal verification succeeded ==="
