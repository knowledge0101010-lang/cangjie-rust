---
name: huawei-search
description: "화웨이 생태계 검색 도구. 창제(Cangjie)·CodeArts·HarmonyOS 개발 지식, 사용자 코드베이스, 화웨이 웹 콘텐츠, 로컬 화웨이 설치 환경 4가지 소스를 검색할 때 로드. 'hwsearch', '화웨이 검색', '창제 문서 찾아줘', 'CodeArts 검색', '이 기계의 화웨이 툴체인 확인' 등의 요청에 사용."
---

# Huawei Search (hwsearch)

화웨이 생태계 통합 검색 CLI. 4개 소스를 병렬 검색한다:

| 소스 | 플래그 | 내용 |
|---|---|---|
| ① 개발 지식 | `--docs` | cangjie-coding 지식베이스(knowledge.sqlite3) — 창제 언어·표준라이브러리·stdx·도구·예제. **반드시 `search_docs.py` 인터페이스로만 조회** |
| ② 코드베이스 | `--code` | 사용자의 코드 폴더에서 텍스트/정규식 검색 |
| ③ 웹 콘텐츠 | `--web` | 화웨이 관련 웹 검색 (DuckDuckGo, 최선 노력) |
| ④ 로컬 환경 | `--local` | 설치된 화웨이 소프트웨어·PATH 도구(cjc/cjpm/hdc/ohpm)·환경변수·홈 폴더 스캔 |

## 실행 방법

기준 경로: `<skill-root>` = 이 SKILL.md가 있는 디렉터리.

```bash
# 모든 소스 (①②③)
node "<skill-root>/bin/hwsearch.js" "ArrayList 정렬"

# 소스 지정
node "<skill-root>/bin/hwsearch.js" "HashMap" --docs --domain std
node "<skill-root>/bin/hwsearch.js" "login" --code --root <프로젝트경로>
node "<skill-root>/bin/hwsearch.js" "CodeArts" --web --site developer.huawei.com
node "<skill-root>/bin/hwsearch.js" --local

# 기계 판독용 JSON 출력 (에이전트가 결과를 가공할 때 권장)
node "<skill-root>/bin/hwsearch.js" "질의" --json
```

터미널에 `hwsearch` 명령이 PATH에 있으면 그것을 써도 된다 (`~/bin/hwsearch.cmd`).

## 사용 규칙

1. **질의는 구체적인 심볼/개념 단위**로: "ArrayList reverse"처럼 하나의 인텐트씩. 여러 심볼은 `--json`으로 여러 번 조회하거나 REPL(`-i`)을 쓴다.
2. **docs 결과의 `decision` 필드**를 읽고, `ordinary_use_ready`면 더 전개하지 말고 그 시그니처로 코딩한다. 예외·경계·전체 예例이 필요할 때만 해당 ID를 `search_docs.py --view leaves`로 확장한다 (cangjie-coding 스킬 참조).
3. **웹 결과는 짧은 발췌+URL만** 제공된다. 인용할 때는 URL과 함께 표기하고, 원문을 장문 복사하지 않는다.
4. **local 스캔은 읽기 전용**이다. 설치 경로·버전 확인 용도로만 사용하고 파일을 임의로 수정하지 않는다.
5. 코드베이스 검색 루트는 `--root`로 명시한다. 없으면 현재 작업 폴더가 기준.

## 대화형 모드

연속 질의에는 REPL이 편하다:

```text
hwsearch -i
hwsearch> :docs cjpm.toml 설정
hwsearch> :code TODO
hwsearch> :local cangjie
hwsearch> :quit
```

## 한계

- 웹 검색은 외부 의존(DuckDuckGo HTML)이라 실패 시 안내 문구로 대체된다. 그때는 `web_search` 도구를 대신 쓴다.
- docs 소스는 cangjie-coding 스킬이 설치된 머신에서만 동작한다.
