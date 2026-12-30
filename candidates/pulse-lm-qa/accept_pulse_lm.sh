#!/usr/bin/env bash
# Rebuild PULSE LM near/far meshes from the packed game source and run all 8 QA checks.
# Usage:
#   bash candidates/pulse-lm-qa/accept_pulse_lm.sh
#   bash candidates/pulse-lm-qa/accept_pulse_lm.sh --reuse-ingame
# Exit 0: all eight items pass. Exit 1: one or more acceptance items fail.
set -euo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
REPO="$(dirname "$(dirname "$HERE")")"
PY=/usr/bin/python3
if [ -n "${PULSE_PY:-}" ]; then PY="${PULSE_PY:-}"; fi
REUSE=0
if [ "$#" -gt 0 ]; then
 case "$1" in
  --reuse-ingame) REUSE=1 ;;
  *) echo "Unknown option: $1" >&2; exit 2 ;;
 esac
fi
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
TMP="$(mktemp -d /tmp/pulse-lm-accept-XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
renice -n 10 -p $$ >/dev/null 2>&1 || true

node "$HERE/tools/extract.mjs" "$REPO" "$TMP/rebuilt"
for file in car8.bin far8.bin; do
 cmp "$TMP/rebuilt/$file" "$HERE/baseline/$file"
done

"$PY" "$HERE/tools/analyze.py" --near "$TMP/rebuilt/car8.bin" --far "$TMP/rebuilt/far8.bin" --out "$HERE/data" --repo "$REPO"
"$PY" "$HERE/tools/supplement.py"
"$PY" "$HERE/tools/render_qa.py"
if [ "$REUSE" = 0 ]; then
 if timeout --kill-after=15 600 node "$HERE/tools/test_ingame.cjs" "$HERE"; then :; else
   echo "Isolated game test did not pass; see data/ingame.json." >&2
 fi
fi
cp "$TMP/rebuilt/extraction.json" "$HERE/data/rebuilt.json"
"$PY" "$HERE/tools/acceptance.py" "$TMP/rebuilt"
