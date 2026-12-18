#!/usr/bin/env bash
# verification: run everything available, skip missing toolchains
#
#   bash scripts/verify.sh           # all checks (skips missing toolchains)
#   bash scripts/verify.sh --light   # python only: engine self + golden, sketches
#
# SDK env script is opt-in:
#   CHANGHAN_ENVSETUP=/path/to/envsetup.sh bash scripts/verify.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
LIGHT=0
[[ "${1:-}" == "--light" ]] && LIGHT=1

echo "== engine tests (self + golden) =="
python3 -m engine test

echo "== python sketch =="
python3 sketches/python/sketch.py

if [[ "$LIGHT" -eq 1 ]]; then
  echo "VERIFY_OK (light: cargo/cjpm skipped)"
  exit 0
fi

if command -v cargo >/dev/null 2>&1; then
  echo "== rust sketch =="
  (cd sketches/rust && cargo test -q)
else
  echo "skip: no cargo, rust sketch skipped"
fi

if [[ -n "${CHANGHAN_ENVSETUP:-}" && -f "$CHANGHAN_ENVSETUP" ]]; then
  # shellcheck disable=SC1090
  source "$CHANGHAN_ENVSETUP" >/dev/null
fi
if [[ -n "${CANGJIE_HOME:-}" ]]; then
  export PATH="$CANGJIE_HOME/bin:${CANGJIE_HOME}/tools/bin:$PATH"
fi

if command -v cjpm >/dev/null 2>&1; then
  echo "== cangjie sketch =="
  (cd sketches/cangjie && cjpm build && cjpm run)
  echo "== examples =="
  for f in examples/*.cjh; do
    echo "-- $f"
    python3 -m engine run "$f"
  done
else
  echo "skip: no cjpm on PATH, cangjie/examples skipped (translate + golden already verified above)"
fi

echo "FULL_OK"
