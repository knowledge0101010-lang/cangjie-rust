# cangjie-forge — 인수 보고 (HANDOFF, v0.5.0)

"허용 라이선스 기반 + 자체 기술 + 적절한 라이선스 재공개" 공식을 그대로 실행한 상태.

## v0.5.0 완료 사항

1. **MIT LICENSE 추가** — 루트 `LICENSE` (공식의 재공개 성분)
2. **`--only` 복수 확장자** (창제 코어): `--only cj,md,txt` 형식. `matchesExt` 헬퍼 공개 + 단위 테스트 7케이스. fixture 검증 통과 (`cj,md` → a.cj+b.md만, `js` → c.js만)
3. **codeGlobs 실제 필터 연결** (Node): `--use-ext-globs` — 감지된 확장의 `capabilities.codeGlobs`가 검색 파일 필터로 작동. `[ext:cangjie-support] … 글로브 필터 적용: *.cj` 주석 확인
4. **다중 cjpm 프로젝트 게이트**: `--cjcheck <dir>`이 루트에 cjpm.toml이 없으면 depth-1 하위(최대 10개)를 자동 탐색해 각각 게이트. 실측: cangjie-forge 루트 → cangjie 서브프로젝트 자동 발견 → FMT(8파일)+BUILD+TEST PASS, exit 0

## 최종 검증

| 게이트 | 결과 |
|---|---|
| cj-harness BUILD / TEST (단위 22/22) | OK ok |
| `--only` 복수 확장자 fixture | 정확 |
| `--use-ext-globs` 실사용 | 필터 적용 확인 |
| 다중 cjpm 게이트 | PASS, exit 0 |
| 전체 CI (`npm test`) | **exit 0** |
| PATH 바이너리 | v0.5.0 재설치 확인 |
| 설치 스킬 동기화 | bin/lib 최신 (cangjie·codebase·util 포함) |

버전 경위: 0.4.0(양 세션 병합) → 0.5.0(복수 확장자 기능). 테스트 21→22개.

## 폴더별 상태

- `cangjie/` — ✅ v0.5.0 (search/scan/kb/tlscheck, 22테스트)
- `tools/hwsearch/` — ✅ --use-ext-globs + 다중 cjcheck
- `extensions/` — ✅ 2종 (codeGlobs 연결 완료)
- `apps/codeforge-agent/` — ✅ cangjie_gate 유지
- `LICENSE` — ✅ MIT
- 설치 스킬 — ✅ 동기화 완료

## 다음 세션 할 일

1. ~~`kb`·`tlscheck`의 `--json` 출력~~ **완료 (v0.6.0, 볼트 세션)**: `kb query --json`·`tlscheck --json` — 스키마는 아래 "JSON 출력 계약" 참조, Node 소비측 연결은 다음 과제
2. 확장 매니페스트에 `gateCommand` 자동 연결 (cangjie-support의 --cjcheck 힌트 활용)
3. 게이트 실패 시 오류 스니펫 자동 추출 (BUILD FAIL 시 원시 오류 첫 10줄)
4. 영구 위치(~/cangjie-vibe/repos/cangjie-forge) 동기화 — 볼트 세션 수행 예정, v0.5.0 기준으로

## 게이트 재실행

```bash
H=/c/Users/knowl/projects/cj-harness/target/release/bin/main.exe
P=C:/Users/knowl/.vibe/scratch/2b8154c0-5e15-41ba-8e21-65a1f275b537/cangjie-forge/cangjie
$H agent "BUILD $P"   # → OK ok
$H agent "TEST $P"    # → OK ok (22개)
# 전체 CI: cd cangjie-forge && npm test
# 다중 게이트: node tools/hwsearch/bin/hwsearch.js --cjcheck <워크스페이스 루트>
```

## 원칙 (유지)

- 독점 소프트웨어 코드 읽기·추출·재현 금지 (구조 참고만)
- 창제 API는 KB 계약(QUERY) → 구현 → 게이트(BUILD/TEST) → 교훈(LESSON)
- 모든 코드 오리지널, MIT 재공개

## JSON 출력 계약 (v0.6.0, 볼트 세션 구현)

`kb query --json` (stdout 1줄, 항상 유효 JSON — Node JSON.parse 검증 완료):
  {"tool":"hwsearchcj","version":"0.6.0","command":"kb query","db":..,"pattern":..,"count":N,
   "hits":[{"path":"rel","line":1,"text":".."}], "error":".."(실패시에만)}

`tlscheck --json`:
  {"tool":"hwsearchcj","version":"0.6.0","command":"tlscheck","url":..,"host":..,
   "status":"ok"|"tls-fail"|"error","httpStatus":N(-1=무응답),"message":".."}

- 이스케이프: RFC 8259 준수(", \, \n, \r, \t — 그 외 제어바이트는 제거)
- 버전 필드는 CLI_VERSION(package.json 동기)
