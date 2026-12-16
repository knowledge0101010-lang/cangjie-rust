# Cangjie Forge — Cursor용 창제(Cangjie) 개발 도구와 창한 한글 번역 엔진

> ## 🔀 통합 정본 안내 — `cangjie-rust`
>
> 2026-12-16에 이 저장소와 `changhan-bridge`의 자산은 단일 정본 **`cangjie-rust`**(Cangjie-Rust; 로컬 `work/changjie-arkts-rust/`, 원격 예정 `knowledge0101010-lang/cangjie-rust`)로 **완전히 통합**되었습니다.
> 이 저장소는 이력 보존용이며, 신규 개발·검증(FDE 단일 진입점 `./fde`, 5관문 원장, CodeArts SDD 문서)은 `cangjie-rust`에서 진행합니다.

Cangjie Forge는 화웨이 창제(Cangjie, 仓颉) 코드를 Cursor에서 다루기 위한 비공식 개발 워크스페이스입니다. 문법 강조·LSP·빌드/린트/포맷 명령을 제공하는 에디터 확장(`extension/`), 한글 표면 문법 `.cjh`를 창제 코드 `.cj`로 번역하는 창한(Changhan) 엔진(`changhan/`), 그리고 예제 앱·레슨·플레이그라운드를 한 저장소에서 관리합니다. 창제 SDK 자체는 포함하지 않으므로 별도로 설치한 SDK 경로를 지정해야 합니다.

---

## 🌟 핵심 구성 요소

### 1. Cursor 에디터 지원 (`extension/`)
Huawei [仓颉编程语言](https://cangjie-lang.cn/) SDK를 대상으로 한 비공식 지원 도구 모음:
- 문법 강조 (TextMate `.cj`; 출처는 `PROVENANCE.md` 참고)
- LSP 지원 (`LSPServer`)
- Build / Run / Test / Lint (`cjpm` + `cjlint`)
- Format (`cjfmt`)
- SDK Doctor & Playground (`apps/`, `playground/`)

### 2. 창한 (Changhan) — 한글 창제 번역 엔진 (`changhan/`, `./cjh`)
창제(Cangjie) 언어 위에 올린 **완전 한글 개발 표면**:
- `.cjh` (한글 창제 코드) → `cjh translate` → `.cj` (창제 코드)
- `cjh test`: 내장 자체·골든 테스트 실행
- 카카오 API 및 AIOS 에이전트 연동 지원 (`changhan/examples/04_카카오_알림.cjh`)

```bash
# 한글 창제 코드 번역 및 테스트
./cjh test
./cjh translate changhan/examples/01_안녕.cjh
```

### 3. Filebox & MCP 오퍼레이터 (`tools/deepseek-filebox/`)
- SQLite 기반 가상 파일박스 인덱싱 및 MCP 서버
- 비-Windows 헤드리스 가상 해상도 오퍼레이터 지원

---

## 🚀 빠른 시작

```bash
# 1. 창한(한글 표면) 번역 검증
./cjh test

# 2. 예제 번역 실행
./cjh translate changhan/examples/01_안녕.cjh

# 3. 도구 모음 테스트
cd tools/deepseek-filebox && python3 -m pytest tests/

# 4. 설치·네트워크 없이 로컬 정적 검증 (셸/JSON/TOML/Python, 창한 자체 테스트)
./scripts/verify-local.sh
```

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

SDK를 `C:\cangjie` 이외에 두었다면 설정에서 `cangjieCursor.sdkPath` 를 지정하세요
(예: `D:\\sdk\\cangjie`). Cursor에서 `Cangjie: Doctor` 명령으로 상태표를 확인할 수 있습니다.

### 1.1.0 에서 고친 Windows 호환성
- 툴 탐색 시 `.exe` 접미사 처리 (`cjc`, `cjpm`, `cjfmt`, `cjlint`, `LSPServer`) — 이전에는 SDK를 아예 못 찾았습니다
- 런타임 디렉터리 이름 `windows_x86_64_cjnative` 계산 (`win32_x64_cjnative` 로 잘못 조립되던 문제, 없으면 실제 디렉터리를 스캔)
- `1.2.x` 이상을 official 프로파일로 인식 (이전에는 `unknown`)
- 터미널 명령: 셸별 `cd`/구분자 처리 — PowerShell 5.1 에서 `&&` 미지원 문제 해결, cmd 는 `cd /d`
- 경로 인용을 cmd/PowerShell 공통 규칙(`""`)으로 통일
- `cjlint` 를 단일 호출로 정리 (`-f <file|dir>`), `cjfmt`/`cjpm` 은 절대경로 실행
- Windows 후보 SDK 경로(`C:\cangjie`, `%ProgramFiles%\Cangjie`, `%LOCALAPPDATA%\Cangjie`, `%USERPROFILE%\tools\cangjie-sdk\cangjie`) 추가
- `.vscode/tasks.json` 에 Windows(cmd) 오버라이드 추가

> 디버깅: 이 확장은 DAP를 포함하지 않습니다. 디버거(`dap_server.exe`)는 공식
> `IDE-Innovation-Lab.cangjie` 확장에 들어 있으므로, 동시 설치 시 languageId `Cangjie`
> 충돌에 주의하세요 (`Cangjie: Doctor` 가 경쟁 확장 목록을 보여줍니다).

## 라이선스 및 고지
- 이 프로젝트는 Huawei의 공식 제품이 아닙니다. 창제 언어와 SDK의 권리는 Huawei에 있으며, SDK는 별도로 설치해야 합니다.
- 창한(Changhan) 엔진은 독자적인 한글 DSL 번역 계층입니다.
