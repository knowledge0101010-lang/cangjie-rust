# 창한 (Changhan)

> ## 🔀 통합 정본 안내 — `cangjie-rust`
>
> **이 저장소는 아카이브입니다.** 구 이름 `change-rust` → 현재 이름 `cangjie-rust-archive` (2026-12-18 개명).
>
> 이 저장소의 자산은 단일 정본 **[`cangjie-rust`](https://github.com/knowledge0101010-lang/cangjie-rust)**(Cangjie-Rust)로 **전면 병합**되었습니다 — 2026-12-16 자산 통합에 이어 2026-12-18 git 이력 10커밋 전체가 `changhan/` 서브트리로 이식되었습니다(구 통합 경로: 2026-11-12 `cangjie-forge` PR #4).
>
> | 항목 | 내용 |
> |------|------|
> | **이관 범위** | 창한 번역 엔진(`changhan/engine`, `cjh` CLI), 예제(`changhan/examples/`), 골든 테스트, 스펙 문서 전체 |
> | **통합 후 위치** | `cangjie-rust`의 `changhan/` + 저장소 루트의 `./cjh` 래퍼 |
> | **이후 개발** | FDE 단일 진입점 `./fde`, 5관문 원장, CodeArts SDD 문서를 포함한 **모든 활성 개발은 `cangjie-rust`에서 진행**됩니다 |
>
> 이 저장소는 이력 보존용입니다. **신규 이슈·PR·기능 추가는 `cangjie-rust`로** 보내 주세요.

> **Notice:** **창한 (Changhan)** targets the **Cangjie programming language (창제)**.  
> It is not the upstream owner/originator of Cangjie (창제); the SDK is not redistributed here. See [`NOTICE.md`](./NOTICE.md).

**창한 (Changhan)** 은 **Cangjie programming language (창제)** 위에 올린 **완전 한글 표면**입니다.  
한(Han) 언어의 한글 UX를 참고하되, 독립 컴파일러가 아니라 **번역 엔진**으로 공식 `.cj` 소스를 만듭니다.

```text
.cjh (한글)  →  cjh 번역  →  .cj (공식 창제)  →  cjpm build / run
```

창제 문법은 러스트(Rust)·한(Han)과 다릅니다. → [spec/CANGJIE_VS_RUST.md](spec/CANGJIE_VS_RUST.md)

## 빠른 시작

SDK 없이 번역 엔진만 검증할 수 있습니다 (Python 3.11+, 표준 라이브러리만):

```bash
./cjh test                                  # 자체·골든 테스트 (SDK 불필요)
./cjh translate examples/01_안녕.cjh        # .cj 변환 결과만 출력
bash scripts/verify.sh --light              # 파이썬 검증만
bash scripts/verify.sh                      # cargo/cjpm이 있으면 함께, 없으면 건너뜀
```

예제를 실제로 실행하려면 공식 창제 SDK 1.0.5(`cjpm`/`cjc`)가 필요합니다:

```bash
export CANGJIE_HOME=/path/to/cangjie-official-1.0.5/cangjie
export PATH="$CANGJIE_HOME/bin:$CANGJIE_HOME/tools/bin:$PATH"

./cjh run examples/01_안녕.cjh
# → 안녕하세요
```

`run`은 추적 중인 `smoke_proj/src/main.cj`를 변환본으로 덮어씁니다.
SDK 환경 스크립트를 쓰려면 `CHANGHAN_ENVSETUP=/path/to/envsetup.sh`로
명시적으로 지정하세요 (자동 탐색·실행하지 않습니다).

## 문서

| 문서 | 내용 |
|------|------|
| [NOTICE.md](NOTICE.md) | 화웨이·창제 비소유·비공식 고지 |
| [LEARN.md](LEARN.md) | 분리 학습 진행판 |
| [spec/KEYWORD_MAP.md](spec/KEYWORD_MAP.md) | 한글 ↔ 창제 키워드 대응 |
| [spec/CANGJIE_VS_RUST.md](spec/CANGJIE_VS_RUST.md) | 창제 ≠ 러스트 / 한 |
| [SCORE.md](SCORE.md) | 호스트 채택 결과 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 이관 이후 기여 안내 (활성 개발은 `cangjie-rust`) |
| [SECURITY.md](SECURITY.md) | 보안 신고·신뢰 경계 |

## 하지 않는 일

- 한(Han)급 독립 LLVM 컴파일러를 창제 대체품으로 출시하지 않음
- 산술·비교·대입 연산자 한글화 (한도 C 기호 유지)

## 관련

국산 언어 랩 **이도 / 금척**(`geumcheok`)과는 별개입니다. **창한 (Changhan)** 은 **Cangjie programming language (창제)** 한글 번역 엔진에 집중합니다.
