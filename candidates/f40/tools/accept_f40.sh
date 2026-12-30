#!/usr/bin/env bash
# F40 基準量測：單執行緒、低優先權，不修改遊戲資產。
set -euo pipefail
cd "$(dirname "$0")/../../.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
nice -n 10 node candidates/f40/tools/extract.mjs
nice -n 10 /usr/bin/python3 candidates/f40/tools/qa.py
nice -n 10 /usr/bin/python3 candidates/f40/tools/acceptance.py
nice -n 10 /usr/bin/python3 candidates/f40/tools/render.py

nice -n 10 /usr/bin/python3 candidates/f40/tools/diagnostic.py
