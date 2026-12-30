#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
BPY="/home/box/apps/blender-5.3.1/5.3/python/bin/python3.13"
"$BPY" "$ROOT/candidates/bmw-m4-g82/v3/tools/verify_m4_v3.py" widebody "$@"
