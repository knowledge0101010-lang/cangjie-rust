# cangjie-rust — 창제(Cangjie) 통합 정본 워크스페이스

> ## 🔀 통합 정본 안내
>
> 이 저장소 **`cangjie-rust`** 는 다음 세 계열의 자산과 **git 이력 전체**를 보존하며 병합한 단일 정본입니다 (2026-12-18 병합).
>
> | 출처 | 상태 | 계승 자산 |
> |------|------|-----------|
> | `cangjie-forge` (개인, Mac 계열 main) | 아카이브 | Cursor 확장(`extension/`), 창한 통합본(`changhan/`), ArkTS-Rust 변환 산출물(`arkts-rust/`), 예제 앱·레슨·플레이그라운드 |
> | `changhan-bridge` (공개 아카이브) | 아카이브 | 창한 번역 엔진 원조 이력 10커밋, `spec/`·`tracks/`·`sketches/`·`smoke_proj/` |
> | `cangjie-forge` 로컬 v0.3~v0.7.0 (Windows 도구 라인) | 병합 완료 | `cangjie/` hwsearchcj 네이티브 검색 코어, `tools/hwsearch/` CLI, 확장 체계, CodeForge Agent |
>
> 이후 모든 활성 개발·이슈·PR은 **이 저장소에서** 진행합니다.

화웨이 창제(Cangjie, 仓颉) 생태계를 다루는 통합 오리지널 워크스페이스입니다. 창제 SDK 자체는 포함하지 않으며 별도 설치한 SDK 경로를 지정해야 합니다. 창한(Changhan) 한글 표면 엔진은 창제 언어 위의 독자적인 번역 계층입니다 — 창제의 공식 소유권은 Huawei에 있습니다([`changhan/NOTICE.md`](./changhan/NOTICE.md)).

---

## 🌟 핵심 구성 요소

### 1. Cursor 에디터 지원 (`extension/`)
- 문법 강조 (TextMate `.cj`; 출처는 `PROVENANCE.md` 참고)
- LSP 지원 (`LSPServer`), Build / Run / Test / Lint (`cjpm` + `cjlint`), Format (`cjfmt`)
- SDK Doctor & Playground (`apps/`, `playground/`)

### 2. 창한 (Changhan) — 한글 창제 번역 엔진 (`changhan/`, `./cjh`)
- `.cjh` (한글 창제 코드) → `cjh translate` → `.cj` (창제 코드)
- `cjh test`: 내장 자체·골든 테스트 실행
- 카카오 API 및 AIOS 에이전트 연동 예제 (`changhan/examples/`)
- 스펙 문서(`changhan/spec/`), 학습 트랙(`changhan/tracks/`), 골든 테스트(`changhan/golden/`)

### 3. ArkTS-Rust 변환 (`arkts-rust/`)
- 원본 `.cj` 66종 보존 + 변환 산출물 132종 (Rust/ArkTS 변환 트랙·계약 테스트)

### 4. hwsearchcj — 창제 네이티브 검색 코어 (`cangjie/`)
- `search/scan/help` CLI (cjc 1.2.1, substring + std.regex)
- 로컬 화웨이 환경 스캔 + 툴체인 검출, 단위 테스트

### 5. hwsearch — 통합 검색·게이트 CLI (`tools/hwsearch/`)
- 5개 소스: docs/code/web/local + `--cj`
- `--cjcheck` 게이트 (cjfmt + BUILD + TEST), kb 쿼리·tlscheck (`--json` 기계 판독 출력)
- 게이트 실패 시 원시 컴파일러 오류 스니펫 첨부 (v0.7.0)

### 6. Filebox & MCP 오퍼레이터 (`tools/deepseek-filebox/`)
- SQLite 기반 가상 파일박스 인덱싱 및 MCP 서버
- 비-Windows 헤드리스 가상 해상도 오퍼레이터 지원

---

## 🚀 빠른 시작

```bash
# 0. FDE 단일 진입점 — 5관문 전체 실행 + 원장(.fde/ledger.jsonl) 기록
bash fde gate all

# 1. 창한(한글 표면) 번역 검증
./cjh test
./cjh translate changhan/examples/01_안녕.cjh

# 2. hwsearchcj 네이티브 코어 빌드·테스트 (창제 SDK 필요)
cd cangjie && cjpm build && cjpm test && cd ..

# 3. hwsearch 게이트 + Node 테스트
npm test
node tools/hwsearch/bin/hwsearch.js --cjcheck ./cangjie

# 4. Filebox 테스트
cd tools/deepseek-filebox && python3 -m pytest tests/ && cd ..

# 5. 설치·네트워크 없이 로컬 정적 검증 (셸/JSON/TOML/Python, 창한 자체 테스트)
./scripts/verify-local.sh
```

## 🥋 FDE 운영 — `./fde` · 5관문 원장

모든 변경은 **5관문**(정적 검증 → 창한 골든 → 창제 빌드 → 창제 시험 → 도구·게이트 회귀)을 통과하며,
결과는 **원장** `.fde/ledger.jsonl`에 자동 기록됩니다(실패도 기록 — 실패는 데이터).

```bash
bash fde gate all     # 5관문 전체 실행 + 원장 기록
bash fde gate 3      # 관문 개별 실행
bash fde ledger      # 원장 요약·통계
bash fde status      # 도구체인 감지 + 최근 기록
```

설계 문서(CodeArts SDD): [`docs/sdd/`](./docs/sdd/) — 아키텍처·관문/원장 스키마·CodeArts 연동 절차.

## 🪟 Windows 지원 (확장 1.1.0+)

전제: Huawei 공식 SDK `windows-x64`(1.2.x), Node.js LTS. 설치 기본 경로는 `C:\cangjie`.

| 항목 | Windows 경로 / 값 |
|------|-------------------|
| SDK 루트 | `C:\cangjie` (권장: `CANGJIE_HOME` 환경변수) |
| 컴파일러 | `bin\cjc.exe` |
| 패키지 매니저 | `tools\bin\cjpm.exe` |
| 린트 / 포맷 | `tools\bin\cjlint.exe`, `tools\bin\cjfmt.exe` |
| LSP | `tools\bin\LSPServer.exe` (stdio) |
| 런타임 DLL | `runtime\lib\windows_x86_64_cjnative` (PATH에 자동 추가) |
| 셸 | cmd / Windows PowerShell 5.1 / PowerShell 7 / Git Bash 자동 감지 |

```powershell
# 1) 확장 빌드 + 설치 (VSIX 생성 후 Cursor에 설치)
powershell -ExecutionPolicy Bypass -File scripts\install-windows.ps1 -PersistEnv

# 2) 툴체인 실제 검증 (cjc 컴파일·실행, cjpm init/build, LSPServer 기동)
powershell -ExecutionPolicy Bypass -File scripts\verify-windows.ps1
```

SDK를 `C:\cangjie` 이외에 두었다면 설정에서 `cangjieCursor.sdkPath` 를 지정하세요.
Cursor에서 `Cangjie: Doctor` 명령으로 상태표를 확인할 수 있습니다.

## 병합 이력

```
cangjie-rust main
├── cangjie-forge main (13커밋, Mac 계열) — changhan/ 통합 + arkts-rust + 확장
│   └── (2026-11-12 changhan-bridge PR #4 콘텐츠 통합)
├── changhan-bridge main (10커밋, 공개 아카이브) — changhan/ 서브트리로 이식
└── cangjie-forge 로컬 v0.3~v0.7.0 (5커밋, Windows 도구 라인) — hwsearchcj/hwsearch
```

2026-12-18: 병합 완료 후 **FDE 진입점 `./fde`·5관문 원장·CodeArts SDD 문서** 추가
(원래 `work/changjie-arkts-rust/`에 있던 자산은 유실되어 본 저장소의 실제 게이트로 재구성 — 설계: [`docs/sdd/02-5관문-원장.md`](./docs/sdd/02-5관문-원장.md)).

각 원본 저장소는 이력 보존용이며, 신규 이슈·PR·기능 추가는 이 저장소로 보내 주세요.

## 라이선스 및 고지
- 이 프로젝트는 Huawei의 공식 제품이 아닙니다. 창제 언어와 SDK의 권리는 Huawei에 있으며, SDK는 별도로 설치해야 합니다.
- 창한(Changhan) 엔진은 독자적인 한글 DSL 번역 계층입니다.
- 창제 네이티브 코드(`cangjie/`)와 도구는 처음부터 직접 작성된 오리지널입니다 — 독점 코드 추출·재현 없음.
