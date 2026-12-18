# SDD 03 — CodeArts Agent · Cursor 연동

## 1. 목적

CodeArts Agent(및 Cursor) 같은 에이전트 IDE가 이 저장소를 감지·게이트·확장하는 절차를 규정한다.
본 저장소의 폴더 체계는 CodeArts식 확장 구조(구조만)에서 영감을 받았으며 모든 코드는 오리지널이다.

## 2. 프로젝트 감지

| 신호 | 경로 | 감지 결과 |
|------|------|-----------|
| `cjpm.toml` | `cangjie/` | 창제 프로젝트 → `extensions/cangjie-support` 적용 |
| `package.json` + `main.js` | `apps/codeforge-agent/` | Electron 앱 → `extensions/codeforge-agent-support` |
| `*.cjh` | `changhan/examples/` | 창한 한글 표면 → `./cjh` 번역 경로 |

감지 규칙 구현체: `tools/hwsearch/lib/extensions.js` (`detectProject` — marker·gateCommand 노출,
v0.7.0부터 주석 라인에 `게이트: hwsearch --cjcheck` 힌트 자동 연결).

## 3. 게이트 CI

CodeArts Agent·Cursor에서 코드 수정 후 반드시:

```bash
bash fde gate all      # 5관문 + 원장 기록 (SDD 02)
bash fde ledger        # 결과 확인
```

- 원장(`.fde/ledger.jsonl`)은 커밋에 포함한다 — 에이전트의 작업 증뢰 기록.
- `.fde/gate*.log`는 커밋하지 않는다.

## 4. 창제 확장 (`extension/`)

- 대상: 창제 SDK windows-x64 1.2.x (`C:\cangjie`, `CANGJIE_HOME` 권장)
- 기능: 문법 강조·LSP(`LSPServer`)·Build/Run/Test(`cjpm`)·Lint(`cjlint`)·Format(`cjfmt`)
- 설치: `powershell -File scripts\install-windows.ps1 -PersistEnv`
- 검증: `powershell -File scripts\verify-windows.ps1` (cjc 실컴파일·LSPServer 기동)
- 주의: DAP 디버거는 공식 `IDE-Innovation-Lab.cangjie` 확장 소유 — 동시 설치 시 languageId 충돌 경계.

## 5. 창한 워크플로

```
.cjh 작성 → bash cjh translate <파일> → .cj 확인 → cjpm run (예제 전체 루프는 changhan/scripts/verify.sh)
```

## 6. 금지 사항

1. 창제 SDK 재배포 (SDK는 사용자 로컬 설치만 — `NOTICE.md` 준수)
2. 머신 로컬 절대경로 하드코딩 (`C:/Users/...` — 2026-12-18 HANDOFF.md 제거 사유)
3. 관문 우회 커밋 (원장 기록 없는 "완료" 선언)
4. Huawei 공식 제품으로의 오인 표현 (비공식 도구임을 README·NOTICE로 명시)
