#!/usr/bin/env bash
# 창한 전체 검증
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

# python3가 Windows 스토어 스텁인 환경 회피 — 실제 구동되는 인터프리터 선택
PY=python3
command -v python3 >/dev/null 2>&1 && python3 -c 'import sys' >/dev/null 2>&1 || PY=python

echo "== 엔진 테스트 =="
"$PY" -m engine test

echo "== 파이썬 스케치 =="
"$PY" sketches/python/sketch.py

echo "== 러스트 스케치 =="
if command -v cargo >/dev/null 2>&1; then
  (cd sketches/rust && cargo test -q)
else
  echo "경고: PATH에 cargo 없음 — 러스트 스케치 생략"
fi

if [[ -f ../../system/untitled-bridge/envsetup-mac105.sh ]]; then
  # shellcheck disable=SC1091
  source ../../system/untitled-bridge/envsetup-mac105.sh >/dev/null
fi
if [[ -n "${CANGJIE_HOME:-}" ]]; then
  export PATH="$CANGJIE_HOME/bin:${CANGJIE_HOME}/tools/bin:$PATH"
fi

if command -v cjpm >/dev/null 2>&1; then
  echo "== 창제 스케치 =="
  (cd sketches/cangjie && rm -rf target && cjpm build && cjpm run)
  echo "== 예제 =="
  for f in examples/*.cjh; do
    echo "-- $f"
    "$PY" -m engine run "$f"
  done
else
  echo "경고: PATH에 cjpm 없음 — 창제·예제 실행 생략"
fi

echo "FULL_OK"
