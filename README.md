# Cangjie Forge (창제 포지)

**화웨이 창제(Cangjie, 仓颉) 프로그래밍 언어를 위한 통합 개발·번역 워크스페이스**  
Cursor 에디터 공식 확장 지원과 **창한(Changhan) 한글 표면 번역 엔진**이 완벽히 통합된 개발 환경입니다.

---

## 🌟 핵심 구성 요소

### 1. Cursor 에디터 지원 (`extension/`)
Huawei **official** [仓颉编程语言](https://cangjie-lang.cn/) 지원 도구 모음:
- 문법 강조 (공식 TextMate `.cj`)
- LSP 지원 (`LSPServer`)
- Build / Run / Test / Lint (`cjpm` + `cjlint`)
- Format (`cjfmt`)
- SDK Doctor & Playground (`apps/`, `playground/`)

### 2. 창한 (Changhan) — 한글 창제 번역 엔진 (`changhan/`, `./cjh`)
창제(Cangjie) 언어 위에 올린 **완전 한글 개발 표면**:
- `.cjh` (한글 창제 코드) → `cjh 번역` → `.cj` (공식 창제 코드)
- `cjh test`: 100% 검증 완료
- 카카오 API 및 AIOS 에이전트 연동 지원 (`changhan/examples/04_카카오_알림.cjh`)

```bash
# 한글 창제 코드 번역 및 테스트
./cjh test
./cjh translate changhan/examples/01_안녕.cjh
```

### 3. Filebox & MCP 오퍼레이터 (`tools/deepseek-filebox/`)
- SQLite 기반 가상 파일박스 인덱싱 및 MCP 서버
- 비-Windows 헤드리스 가상 해상도 오퍼레이터 지원 (17개 테스트 전원 통과)

---

## 🚀 빠른 시작

```bash
# 1. 창한(한글 표면) 번역 검증
./cjh test

# 2. 예제 번역 실행
./cjh translate changhan/examples/01_안녕.cjh

# 3. 도구 모음 테스트
cd tools/deepseek-filebox && python3 -m pytest tests/
```

## 라이선스 및 고지
- 창제 언어 공식 SDK 저작권은 Huawei에 있으며, 본 프로젝트는 개발자 생산성 향상을 위한 통합 도구 모음입니다.
- 창한(Changhan) 엔진은 독자적인 한글 DSL 번역 계층입니다.
