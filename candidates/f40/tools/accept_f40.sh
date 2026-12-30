#!/usr/bin/env bash
# F40 候選模型驗收：從基準 6f4e82f 重建並比對交付檔，只在暫存目錄產生整合封裝。單執行緒、低優先權。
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
# 共用打包檔必須維持基準版本。
for name in Mesh-3.bin Start-16.bin packages.js index.html; do
 git show 6f4e82f95481a1f1e4507478b2afa3917fc6cd7a:"$name" > "$TMP/base-$name"
 cmp "$TMP/base-$name" "$name"
done
nice -n 10 /usr/bin/python3 candidates/f40/tools/package_fix.py --out "$TMP/integration" > "$TMP/integration.log" || { cat "$TMP/integration.log" >&2; exit 1; }
tail -n 1 "$TMP/integration.log"
# 最低限度檢查到此結束；碰撞、穿模與輪組掃掠改由 Dot 負責。
echo "F40 重建、格式、role 12、範圍及暫存封裝檢查通過。"
