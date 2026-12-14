# Cangjie Forge — Cursor용 창제(Cangjie) 개발 도구와 창한 한글 번역 엔진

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

## 라이선스 및 고지
- 이 프로젝트는 Huawei의 공식 제품이 아닙니다. 창제 언어와 SDK의 권리는 Huawei에 있으며, SDK는 별도로 설치해야 합니다.
- 창한(Changhan) 엔진은 독자적인 한글 DSL 번역 계층입니다.
