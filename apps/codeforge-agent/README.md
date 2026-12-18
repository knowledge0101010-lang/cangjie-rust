# CodeForge Agent

AI 코딩 에이전트 데스크톱 앱 (Electron). 사용자의 작업 폴더를 열고 자연어로
요청하면, 에이전트가 파일을 읽고·수정하고·명령을 실행합니다.
모든 코드는 처음부터 직접 작성된 오리지널 구현입니다.

## 실행

```bash
npm install        # 최초 1회
npm start          # 앱 실행
```

Windows에서는 `start-codeforge-agent.cmd` 더블클릭으로도 실행됩니다.

## 최초 설정

1. 상단 우측 **⚙ 설정** 클릭
2. OpenAI 호환 API 정보 입력:
   - **API Base URL**: 예) `https://api.mistral.ai/v1`, `https://api.openai.com/v1`,
     `http://localhost:11434/v1` (Ollama)
   - **API 키**: 해당 서비스의 키 (이 머신에만 저장)
   - **모델**: 예) `mistral-large-latest`
3. 저장 후 **📂 폴더 열기**로 작업 폴더 지정

## 사용 흐름

```
요청 입력 → 모델이 도구 호출 → 승인 요청(읽기 전용은 설정에 따라 자동 승인)
→ 도구 실행 → 결과가 모델로 피드백 → 최종 답변
```

### 에이전트 도구

| 도구 | 설명 | 승인 |
|---|---|---|
| `read_file` | 파일 읽기 (256KB 제한) | 자동(설정 시) |
| `write_file` | 파일 생성/전체 덮어쓰기 | 항상 요청 |
| `edit_file` | 부분 교체 (정확한 문자열 매칭) | 항상 요청 |
| `list_dir` | 폴더 목록 | 자동(설정 시) |
| `search_code` | 텍스트/정규식 검색 | 자동(설정 시) |
| `run_command` | 셸 명령 (60초 타임아웃) | 항상 요청 |

## 보안 설계

- **경로 감금**: 모든 파일 도구는 열린 작업 폴더 안에서만 동작
  (`../` 탈출 차단 — 테스트로 검증됨)
- **contextIsolation**: 렌더러는 preload가 노출한 API만 사용 가능
- **도구 승인**: 쓰기/명령 도구는 항상 사용자 승인 필요
- **시스템 프롬프트 규칙**: 수정 전 상태 확인, 안전한 명령만 사용 지시

## 구조

```
codeforge-agent/
├── main.js               # 메인 프로세스 (창, IPC, 권한)
├── preload.js           # 보안 브리지 (렌더러 유일 노출면)
├── src/
│   ├── agent.js          # 에이전트 루프 (도구 호출 사이클)
│   ├── llm.js            # OpenAI 호환 SSE 스트리밍 클라이언트
│   ├── tools.js          # 도구 스키마 + 실행기
│   ├── workspace.js      # 작업 폴더 (경로 감금, 트리, 파일 연산)
│   └── settings.js       # 설정 저장 (userData/settings.json)
├── renderer/
│   ├── index.html        # 앱 셸 (CSP 적용)
│   ├── styles.css        # 다크 테마
│   └── app.js            # 채팅 UI, 도구 카드, 파일 트리
└── test/
    ├── core.test.js      # 워크스페이스/도구 단위 테스트
    └── agent.e2e.js      # 목업 SSE 서버 기반 전체 루프 테스트
```

## 테스트

```bash
npm test        # 단위 + E2E 전체
```

## 라이선스

MIT — 이 프로젝트의 모든 코드는 오리지널입니다.
