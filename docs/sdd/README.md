# CodeArts SDD — cangjie-rust 설계 문서 세트

> SDD(Software Design Document) — CodeArts Agent·Cursor 등 에이전트 개발 환경에서
> 이 저장소를 다룰 때 참조하는 **스펙 주도 설계 문서**.
> 코드보다 스펙이 먼저다: 이 문서와 실제 구현이 어긋나면 구현이 아니라 **이 문서를 고쳐서 재검토**한다.

| 문서 | 내용 |
|------|------|
| [01-아키텍처.md](./01-아키텍처.md) | 병합 3계열 구조·모듈 지도·의존성 규칙 |
| [02-5관문-원장.md](./02-5관문-원장.md) | `./fde` 진입점·5관문·원장 스키마 설계 |
| [03-codearts-연동.md](./03-codearts-연동.md) | CodeArts Agent·Cursor 연동 절차 (감지·게이트·확장) |

## 원칙

1. **실패는 데이터** — 모든 게이트 실패는 원장(`.fde/ledger.jsonl`)에 기록되며, 기록 없이는 완료가 아니다.
2. **단일 진입점** — 검증·운영 조작은 반드시 `./fde` 경유. 산발적 명령 금지.
3. **원본 비소유** — 창제(Cangjie) 언어·SDK의 권리는 Huawei에 있음([`changhan/NOTICE.md`](../../changhan/NOTICE.md)). 이 저장소는 비공식 도구·번역 계층만 담는다.
4. **이력 보존** — 세 계열(cangjie-forge main / changhan-bridge / 로컬 도구 라인)의 git 이력을 지운 채 재작성하지 않는다.

## 문서 개정 규칙

- 스펙 변경 → SDD 먼저 수정 → `./fde gate all` 재실행 → 원장 기록과 함께 커밋.
- 커밋 메시지에 `sdd:` 접두사로 문서 변경임을 표시.
