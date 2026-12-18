#!/usr/bin/env bash
# full verification
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

# avoid the Windows Store python3 stub: pick an interpreter that actually runs
PY=python3
command -v python3 >/dev/null 2>&1 && python3 -c 'import sys' >/dev/null 2>&1 || PY=python

echo "== engine tests =="
"$PY" -m engine test

echo "== python sketch =="
"$PY" sketches/python/sketch.py

echo "== rust sketch =="
if command -v cargo >/dev/null 2>&1; then
  (cd sketches/rust && cargo test -q)
else
  echo "warn: no cargo on PATH, rust sketch skipped"
fi

if [[ -f ../../system/untitled-bridge/envsetup-mac105.sh ]]; then
  # shellcheck disable=SC1091
  source ../../system/untitled-bridge/envsetup-mac105.sh >/dev/null
fi
if [[ -n "${CANGJIE_HOME:-}" ]]; then
  export PATH="$CANGJIE_HOME/bin:${CANGJIE_HOME}/tools/bin:$PATH"
fi

if command -v cjpm >/dev/null 2>&1; then
  echo "== cangjie sketch =="
  (cd sketches/cangjie && rm -rf target && cjpm build && cjpm run)
  echo "== examples =="
  for f in examples/*.cjh; do
    echo "-- $f"
    "$PY" -m engine run "$f"
  done
else
  echo "warn: no cjpm on PATH, cangjie/examples skipped"
fi

echo "FULL_OK"
