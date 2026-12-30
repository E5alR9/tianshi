#!/usr/bin/env bash
# BRUTE GTX 唯讀基線量測；單執行緒，不重建或修改遊戲模型。
set -euo pipefail
cd "$(dirname "$0")/../.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=/usr/bin/python3
nice -n 10 node candidates/brute-gtx/tools/extract.mjs
nice -n 10 "$PY" candidates/brute-gtx/tools/audit.py
nice -n 10 "$PY" candidates/brute-gtx/tools/summarize.py
nice -n 10 "$PY" candidates/brute-gtx/tools/revise.py
