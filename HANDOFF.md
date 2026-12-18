# cangjie-forge — 인수 보고 (HANDOFF, v0.3)

> v0.3 갱신 (2026-12-18, 볼트 인수 세션): LinkedIn 공식 페이지 게시물 주제를 창제로 구현한
> 두 모듈 추가 — `kb`(단일 파일 지식 기반)와 `tlscheck`(TLS 인증서 호스트명 검증).
> 게이트 최종 상태: BUILD OK / TEST 19/19 OK / 설치본(`~/bin/hwsearchcj.exe`) v0.3.0 동기화.

## v0.3에서 추가된 것

1. **src/kb.cj — 단일 파일 지식 기반** (공식 페이지 "Agent Skills 5→1, SQLite 단일 파일" 주제)
   - `kb build <root> [out]`: 문서 트리를 하나의 인덱스 파일(CJKBI1 형식)로 통합
   - `kb query <db> <pattern> [--max N]`: 재탐색 없이 조회, `searchCode`와 동일한 `rel:line: text` 형식
   - 테스트 4종: 직접 검색과의 바이트 일치(부분문자열·정규식), 없는 파일/잘못된 매직 오류, --max 상한
2. **src/tlscheck.cj — TLS 호스트명 검증** (공식 페이지 "Cangjie 1.2.1: Stricter TLS Checks" 주제)
   - `tlscheck <https-url>`: stdx.net.http+stdx.net.tls로 실제 HTTPS GET, 인증서 호스트명 검증 보고
   - 이 stdx(1.2.0-beta.02.1)에서는 `TlsClientConfig.verifyMode`가 불변·Default 고정 — 완화 모드 자체가 불가능
   - 실측: `TLS OK ... raw.githubusercontent.com (system CA) / HTTP 200`, `cangjie-lang.cn / HTTP 200`
3. **빌드 체계**: stdx 정적 링크(`static\stdx` + `link-option = -lcrypt32`) — stdx DLL 없이 어디서든 실행
   - 근거 교훈 3건 기록: stdx API 버전 편차(KB는 신버전 문서 — TLS 심볼은 stdx.net.tls.common),
     HTTPS 무설정 시 HttpException, crypt32 미링크 시 CertOpenSystemStoreA 부재
4. **교훈 누계**: 9건(v0.2) → 12건(v0.3)

## 최종 검증 결과

| 항목 | 결과 |
|---|---|
| cj-harness BUILD (cjc 1.2.1) | OK ok (537ms) |
| cj-harness TEST — 단위 테스트 11/11 | OK ok (6167ms) |
| 창제 신기능 fixture (substring/`/regex/`/`--max`/에러/툴체인) | 전부 정확 |
| `--cjcheck` 게이트 (cjfmt→BUILD→TEST) | FMT PASS(4파일) + BUILD PASS + TEST PASS |
| REPL `:cjcheck` / `:cj` | 실사용 검증 통과 |
| 확장 로더 (cangjie-support 감지, C:/Windows 오탐 없음) | ALL PASS |
| hwsearch 스모크 (통합 트리 + 설치 스킬 양쪽) | ALL PASS |
| `~/bin/hwsearchcj.exe` PATH 설치 | cmd.exe에서 실적중 확인 (cjlean ArrayList 2건) |

## 이번에 완료된 것 (v0.1 → v0.2)

1. **창제 코어 고도화**: `search.cj`에 `/regex/` 모드(std.regex, Unicode flag), `--max N`, `scan.cj`에 TOOLCHAIN SCAN(cjc/cjpm/cjfmt 실경로 검출). `main.cj` 옵션 파싱(Int64.parse + std.convert).
2. **cjfmt 게이트**: `--cjcheck <dir>`가 이제 `cjfmt -f`(src/*.cj 전부) → BUILD → TEST 순서로 3단계 게이트.
3. **extensions/ 체계**: `extension.json` 매니페스트 + `lib/extensions.js` 로더 + `cangjie-support` 확장(cjpm.toml 감지). `--code` 결과에 `[ext:cangjie-support]` 주석 자동 표기. 설치 스킬은 `~/.agents/extensions/` 참조.
4. **REPL + PATH + 통합**: `:cj`/`:cjcheck` REPL 명령, `~/bin/hwsearchcj.exe` PATH 설치, 루트 `package.json`(npm test → 스모크+게이트)/`README.md`, 설치 스킬 전체 동기화(SKILL.md 옵션 표 갱신 포함).

## 해결된 버그 (교훈 cj-harness 기록 — 총 9건)

- 테스트 자기 매치: 런타임 문자열 조합으로 패턴 생성 (LESSON 기록)
- REPL 닫힌 인터페이스 크래시: safePrompt() 가드
- REPL `:cj`가 `:cjcheck`을 삼킴: 정규식 대안에서 긴 접두어 우선 (`cjcheck|cj`) (LESSON 기록)

## 폴더별 상태

- `cangjie/` — ✅ v0.2 완료 (BUILD/TEST 게이트 녹색, 바이너리 최신)
- `tools/hwsearch/` — ✅ v0.2 완료 (5소스+게이트+확장, 스모크 통과)
- `extensions/cangjie-support/` — ✅ 완료 (로더 검증)
- `apps/codeforge-agent/` — ✅ 소스 클론 보존 (실행 원본은 스크래치 루트)
- 설치 스킬 `~/.agents/skills/huawei-search/` — ✅ 최신 동기화 완료

## 다음 세션 할 일 (우선순위)

1. 창제 코어: `--domain`-식 소스 필터, scan에 `hdc`/`ohpm`(HarmonyOS) 검출 추가, IGNORED 목록 환경설정화
2. extensions: 두 번째 확장 작성으로 체계 검증 (예: `codearts-agent-style` 워크스페이스 감지)
3. `apps/codeforge-agent`: `--cjcheck`를 앱 UI의 도구로 노출하는 것 검토
4. 루트 `npm test`에 창제 게이트 합류 상태로 CI화

## 게이트 재실행

```bash
H=/c/Users/knowl/projects/cj-harness/target/release/bin/main.exe
P=C:/Users/knowl/.vibe/scratch/2b8154c0-5e15-41ba-8e21-65a1f275b537/cangjie-forge/cangjie
$H agent "BUILD $P"   # → OK ok
$H agent "TEST $P"    # → OK ok (11개)
# 경로는 C:/ 형식(Windows), Git Bash /c/ 형식 금지 — 하네스가 못 찾음
```

## 원칙 (유지)

- CodeArts Agent 등 독점 소프트웨어 코드 읽기·추출·재현 금지 (구조 참고만)
- 창제 API는 KB 계약(QUERY) → 구현 → 게이트(BUILD/TEST) → 교훈(LESSON)
- 모든 코드 오리지널
