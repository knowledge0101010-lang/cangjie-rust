# Contributing — 이력 보존 저장소 안내

이 저장소(changhan-bridge)의 자산은
[knowledge0101010-lang/cangjie-forge](https://github.com/knowledge0101010-lang/cangjie-forge)로
전면 이관·통합되었습니다 (PR #4, 2026-11-12 병합). 여기는 이력 보존용입니다.

- **신규 기능·버그 수정·이슈·PR은 `cangjie-forge`로** 보내 주세요.
  통합 후 위치는 `cangjie-forge/changhan/`과 루트의 `./cjh` 래퍼입니다.
- 이 저장소에 직접 들어갈 수 있는 변경은 아카이브 정확성(문서 링크,
  이관 안내), 검증 스크립트(`scripts/verify.sh`)의 이식성, 보안 수정으로
  한정합니다. 엔진 동작을 바꾸는 변경은 골든 파일(`golden/*.cj`)과의
  일치를 깨지 않아야 하며, 원칙적으로 cangjie-forge에서 먼저 이뤄져야 합니다.

## 아카이브 검증

```bash
bash scripts/verify.sh --light   # SDK/cargo 없이: 엔진 자체·골든 테스트
bash scripts/verify.sh           # cargo/cjpm이 있으면 함께 실행, 없으면 건너뜀
```

GitHub Actions 워크플로는 두지 않습니다. 위 로컬 검증이 기준입니다.

## 보안 문제

공개 이슈 대신 [`SECURITY.md`](./SECURITY.md)의 절차를 따라 주세요.
