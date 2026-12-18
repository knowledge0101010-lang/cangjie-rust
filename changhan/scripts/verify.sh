#!/usr/bin/env bash
# 창한 검증 (이력 보존 저장소 — 활성 개발은 cangjie-forge)
#
#   bash scripts/verify.sh           # 가능한 검증 전부 (없는 툴체인은 건너뜀)
#   bash scripts/verify.sh --light   # 파이썬만: 엔진 자체·골든 테스트 + 스케치
#
# 창제 SDK 환경 스크립트가 필요하면 명시적으로 지정한다:
#   CHANGHAN_ENVSETUP=/path/to/envsetup.sh bash scripts/verify.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
LIGHT=0
[[ "${1:-}" == "--light" ]] && LIGHT=1

echo "== 엔진 테스트 (자체 + 골든) =="
python3 -m engine test

echo "== 파이썬 스케치 =="
python3 sketches/python/sketch.py

if [[ "$LIGHT" -eq 1 ]]; then
  echo "VERIFY_OK (light: cargo/cjpm 생략)"
  exit 0
fi

if command -v cargo >/dev/null 2>&1; then
  echo "== 러스트 스케치 =="
  (cd sketches/rust && cargo test -q)
else
  echo "건너뜀: cargo 없음 — 러스트 스케치 생략"
fi

if [[ -n "${CHANGHAN_ENVSETUP:-}" && -f "$CHANGHAN_ENVSETUP" ]]; then
  # shellcheck disable=SC1090
  source "$CHANGHAN_ENVSETUP" >/dev/null
fi
if [[ -n "${CANGJIE_HOME:-}" ]]; then
  export PATH="$CANGJIE_HOME/bin:${CANGJIE_HOME}/tools/bin:$PATH"
fi

if command -v cjpm >/dev/null 2>&1; then
  echo "== 창제 스케치 =="
  (cd sketches/cangjie && cjpm build && cjpm run)
  echo "== 예제 =="
  for f in examples/*.cjh; do
    echo "-- $f"
    python3 -m engine run "$f"
  done
else
  echo "건너뜀: PATH에 cjpm 없음 — 창제·예제 실행 생략 (번역·골든 검증은 위에서 완료)"
fi

echo "FULL_OK"
