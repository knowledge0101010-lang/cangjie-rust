# cangjie-forge

화웨이 생태계 도구의 **통합 오리지널 워크스페이스**. CodeArts Agent의
폴더 체계(구조만)에서 영감을 받았으나 모든 코드는 처음부터 직접 작성된
오리지널입니다 — 독점 코드 추출·재현 없음.

## 구성

```
cangjie-forge/
├── cangjie/                 hwsearchcj — 창제(cjc 1.2.1) 네이티브 검색 코어
│   ├── src/main.cj           CLI 엔트리 (search/scan/help, --max, /regex/)
│   ├── src/search.cj          코드베이스 검색 엔진 (substring + std.regex)
│   ├── src/scan.cj            로컬 화웨이 환경 스캔 + 툴체인 검출
│   └── src/hwsearchcj_test.cj 단위 테스트 11개
├── tools/hwsearch/           hwsearch — 통합 검색 CLI (Node.js)
│   ├── bin/hwsearch.js        5개 소스: docs/code/web/local + --cj
│   └── lib/
│       ├── cangjie.js         --cjcheck 게이트 (cjfmt + BUILD + TEST)
│       └── extensions.js      확장 로더
├── extensions/               확장 체계 (CodeArts식 구조)
│   └── cangjie-support/       cjpm 프로젝트 감지, .cj 인식
└── apps/codeforge-agent/      Electron AI 코딩 에이전트 (소스 클론)
```

## 빠른 시작

```bash
# 창제 코어 빌드/테스트 (게이트: cjc 1.2.1)
cd cangjie && cjpm build && cjpm test

# 통합 CLI — 창제 프로젝트 게이트 (cjfmt → BUILD → TEST)
node tools/hwsearch/bin/hwsearch.js --cjcheck ./cangjie

# 창제 네이티브 코드 검색
node tools/hwsearch/bin/hwsearch.js "ArrayList" --cj --root cangjie
cangjie/target/release/bin/main.exe search "/TODO\.\*/" .

# 확장 감지가 붙는 코드 검색
node tools/hwsearch/bin/hwsearch.js "func" --code --root ./cangjie

# 대화형 REPL (:docs/:code/:web/:local/:cj/:cjcheck)
node tools/hwsearch/bin/hwsearch.js -i
```

PATH 설치: `hwsearch` (Node 래처), `hwsearchcj` (창제 바이너리) — 둘 다 `~/bin`.

## 검색 소스

| 소스 | 플래그 | 설명 |
|---|---|---|
| ① 개발 지식 | `--docs` | cangjie-coding 지식베이스 (search_docs.py 인터페이스) |
| ② 코드베이스 | `--code` | 워크스페이스 텍스트/정규식 검색 + 확장 감지 |
| ③ 웹 콘텐츠 | `--web` | 화웨이 관련 웹 검색 (DuckDuckGo) |
| ④ 로컬 환경 | `--local` | 설치 소프트웨어·홈 폴더·툴체인 스캔 |
| ⑤ 창제 네이티브 | `--cj` | hwsearchcj 바이너리로 검색 위임 |
| 게이트 | `--cjcheck` | cjfmt + cj-harness BUILD + TEST |

## 게이트 규칙 (cj-harness)

창제 코드 수정 시: KB 계약 확인(QUERY) → 구현 → `BUILD` → `TEST` →
교훈 기록(LESSON). 하네스 호출:

```bash
/c/Users/knowl/projects/cj-harness/target/release/bin/main.exe agent "BUILD <dir>"
```

인자는 ASCII만; 한글은 `QUERYF`/`LESSONF` + UTF-8 파일 경유.

## 라이선스

MIT — 전부 오리지널 구현.
