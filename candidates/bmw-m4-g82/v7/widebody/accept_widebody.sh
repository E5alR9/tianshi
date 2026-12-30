#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
BPY="/home/box/apps/blender-5.3.1/5.3/python/bin/python3.13"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
exec nice -n 19 "$BPY" "$ROOT/candidates/bmw-m4-g82/v7/tools/verify_m4_v7.py" widebody "$@"
