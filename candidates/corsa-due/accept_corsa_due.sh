#!/usr/bin/env bash
set -eo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
PY="/usr/bin/python3"
if [ -n "$PYTHON" ]; then PY="$PYTHON"; fi
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
GAME=0
STRICT=0
for arg in "$@"; do
 case "$arg" in
  --game) GAME=1;;
  --strict) STRICT=1;;
  *) echo "Unknown option: $arg" >&2; exit 64;;
 esac
done
"$PY" "$ROOT/tools/run.py"
if [ "$GAME" = 1 ]; then
 node "$ROOT/tools/game_test.cjs"
fi
if [ "$STRICT" = 1 ]; then
 "$PY" "$ROOT/tools/report.py" --strict
else
 "$PY" "$ROOT/tools/report.py"
fi
