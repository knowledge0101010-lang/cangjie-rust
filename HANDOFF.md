# cangjie-forge — 인수 보고 (HANDOFF, v0.4.0 병합 완료)

두 세션의 작업을 **합집합 병합**한 상태로 인수합니다 (볼트 세션의 kb·tlscheck + 본 세션의 v0.3 `--only`/`--skip`/Harmony 스캔).

## 병합 내역 (양쪽 기능 보존)

| 영역 | 본 세션 v0.3 (재적용) | 볼트 세션 v0.3 (보존) |
|---|---|---|
| `src/main.cj` | `--only <ext>`/`--skip <dir>` 파싱 | `kb`·`tlscheck` 명령 |
| `src/search.cj` | onlyExt+extraSkips 시그니처(5인자) | — |
| `src/scan.cj` | HARMONY TOOLCHAIN SCAN(ohpm/hvigorw/hdc) | — |
| `src/kb.cj`·`src/tlscheck.cj` | — | 지식기반·TLS검증 (stdx 정적 링크, -lcrypt32) |
| 테스트 | only 필터·extra skip 2개 (hwsearchcj_test 13개) | kb_test 4 + tlscheck_test 4 → **합계 21개** |
| 앱 | `cangjie_gate` 도구 재적용(apps/ + 테스트) | — |
| 버전 | **0.4.0** (충돌 방지 — 양쪽 모두 0.3.0이었음) | |

## 최종 검증 (병합 후 실측)

| 게이트 | 결과 |
|---|---|
| cj-harness BUILD | OK ok (348ms) |
| cj-harness TEST 21/21 | OK ok (5023ms) |
| `--only cj` 필터 / `--skip` | 정확 동작 (fixture) |
| `kb`/`tlscheck` 명령 | 응답 정상 (인자 오류 안내 포함) |
| `cangjie_gate` (앱 도구 + live) | ALL PASS (FMT+BUILD+TEST) |
| 전체 CI (`npm test` = node 스모크+확장 → 창제 21테스트 → 게이트 → live) | **exit 0** |
| PATH 바이너리 `~/bin/hwsearchcj.exe` | v0.4.0 재설치 확인 |

동기화 사고 교훈: `kb_test.cj`가 구 3인자 `searchCode`를 호출해 병합 직후 TEST 실패 → 5인자로 갱신. **시그니처 변경 시 모든 호출부(타 세션 작성분 포함)를 확인해야 함.**

## 폴더별 상태

- `cangjie/` — ✅ v0.4.0 병합 완료 (search/scan/kb/tlscheck, 21테스트)
- `tools/hwsearch/` — ✅ 무사 (확장 로더 2종 확인)
- `extensions/` — ✅ 2종 (cangjie-support, codeforge-agent-support)
- `apps/codeforge-agent/` — ✅ cangjie_gate 재적용 + 테스트 통과
- `test/` — ✅ extensions.test.js, cangjie-gate.live.js (생존 확인)

## 다음 세션 할 일

1. `--only` 복수 확장자, `kb`·`tlscheck`의 `--json` 출력
2. `codeGlobs`를 실제 검색 필터로 연결
3. 워크스페이스 내 다중 cjpm 프로젝트 게이트
4. 영구 위치(`~/cangjie-vibe/repos/cangjie-forge`) 동기화 — 볼트 세션이 최종 수행 예정

## 게이트 재실행

```bash
H=/c/Users/knowl/projects/cj-harness/target/release/bin/main.exe
P=C:/Users/knowl/.vibe/scratch/2b8154c0-5e15-41ba-8e21-65a1f275b537/cangjie-forge/cangjie
$H agent "BUILD $P"   # → OK ok
$H agent "TEST $P"    # → OK ok (21개)
# 전체 CI: cd cangjie-forge && npm test (경로 C:/ 형식)
```

## 원칙 (유지)

- 독점 소프트웨어 코드 읽기·추출·재현 금지 (구조 참고만)
- 창제 API는 KB 계약(QUERY) → 구현 → 게이트(BUILD/TEST) → 교훈(LESSON)
- 모든 코드 오리지널
