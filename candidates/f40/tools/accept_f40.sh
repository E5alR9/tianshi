#!/usr/bin/env bash
# F40 候選模型驗收：從基準 6f4e82f 重建並比對交付檔與遊戲封裝。單執行緒、低優先權。
set -euo pipefail
cd "$(dirname "$0")/../../.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
TMP="$(mktemp -d /tmp/f40-accept-XXXXXX)"
trap 'rm -rf "$TMP"' EXIT
export F40_QA_DATA="$PWD/candidates/f40/candidate-data"
mkdir -p "$F40_QA_DATA" candidates/f40/extracted
nice -n 10 node candidates/f40/tools/extract.mjs
cp candidates/f40/extracted/extract.json "$F40_QA_DATA/extract.json"
nice -n 10 /usr/bin/python3 candidates/f40/tools/build_fix.py --out "$TMP/media" --extracted candidates/f40/extracted
for name in car16.bin far16.bin; do
 cmp "$TMP/media/$name" "candidates/f40/media/$name"
 sha256sum "candidates/f40/media/$name"
done
nice -n 10 /usr/bin/python3 candidates/f40/tools/check_fix.py
nice -n 10 /usr/bin/python3 candidates/f40/tools/package_fix.py --check
nice -n 10 /usr/bin/python3 candidates/f40/tools/qa.py
nice -n 10 /usr/bin/python3 candidates/f40/tools/acceptance.py
nice -n 10 /usr/bin/python3 candidates/f40/tools/render.py
nice -n 10 /usr/bin/python3 candidates/f40/tools/diagnostic.py
