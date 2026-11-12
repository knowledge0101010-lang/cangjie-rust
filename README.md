# 창한 (Changhan)

> ## 🔀 통합 안내 — 이후 개발은 Cangjie Forge(창제 포지)에서 이어집니다
>
> 이 저장소의 자산은 상위 통합 저장소 **[knowledge0101010-lang/cangjie-forge](https://github.com/knowledge0101010-lang/cangjie-forge)** 로 **전면 이관되어 완전히 통합**되었습니다.
>
> | 항목 | 내용 |
> |------|------|
> | **이관 범위** | 창한 번역 엔진(`changhan/engine`, `cjh` CLI), 예제(`changhan/examples/`), 골든 테스트, 스펙 문서 전체 |
> | **병합 경로** | [PR #4 — feat: merge changhan-bridge into cangjie-forge](https://github.com/knowledge0101010-lang/cangjie-forge/pull/4) · 2026-11-12 `main` 병합 완료 |
> | **통합 후 위치** | `cangjie-forge/changhan/` + 저장소 루트의 `./cjh` 래퍼 |
> | **이후 개발** | Java 17+ → 창제 변환기(J2CJ/CJMP) 등 **모든 활성 개발은 `cangjie-forge`에서 진행**됩니다 |
>
> 이 저장소는 이력 보존용입니다. **신규 이슈·PR·기능 추가는 `cangjie-forge`로** 보내 주세요.

> **Notice:** **창한 (Changhan)** targets the **Cangjie programming language (창제)**.  
> It is not the upstream owner/originator of Cangjie (창제); the SDK is not redistributed here. See [`NOTICE.md`](./NOTICE.md).

**창한 (Changhan)**은 **Cangjie programming language (창제)** 위에 올린 **완전 한글 표면**입니다.  
한(Han) 언어의 한글 UX를 참고하되, 독립 컴파일러가 아니라 **번역 엔진**으로 공식 `.cj` 소스를 만듭니다.

```text
.cjh (한글)  →  cjh 번역  →  .cj (공식 창제)  →  cjpm build / run
```

창제 문법은 러스트(Rust)·한(Han)과 다릅니다. → [spec/CANGJIE_VS_RUST.md](spec/CANGJIE_VS_RUST.md)

## 빠른 시작

```bash
# 공식 창제 SDK 1.0.5 필요 (cjpm / cjc)
export CANGJIE_HOME=/path/to/cangjie-official-1.0.5/cangjie
export PATH="$CANGJIE_HOME/bin:$CANGJIE_HOME/tools/bin:$PATH"

./cjh test
./cjh run examples/01_안녕.cjh
# → 안녕하세요

bash scripts/verify.sh   # 전체 검증
```

## 문서

| 문서 | 내용 |
|------|------|
| [NOTICE.md](NOTICE.md) | 화웨이·창제 비소유·비공식 고지 |
| [LEARN.md](LEARN.md) | 분리 학습 진행판 |
| [spec/KEYWORD_MAP.md](spec/KEYWORD_MAP.md) | 한글 ↔ 창제 키워드 대응 |
| [spec/CANGJIE_VS_RUST.md](spec/CANGJIE_VS_RUST.md) | 창제 ≠ 러스트 / 한 |
| [SCORE.md](SCORE.md) | 호스트 채택 결과 |

## 하지 않는 일

- 한(Han)급 독립 LLVM 컴파일러를 창제 대체품으로 출시하지 않음
- 산술·비교·대입 연산자 한글화 (한도 C 기호 유지)

## 관련

국산 언어 랩 **이도 / 금척**(`geumcheok`)과는 별개입니다. **창한 (Changhan)**은 **Cangjie programming language (창제)** 한글 번역 엔진에 집중합니다.
