# Provenance — `/Volumes/Untitled` → 仓颉编程语言

이 확장 레포의 상용 데모는 외장 볼륨 `/Volumes/Untitled`에 있던 **실재 창제 자료**를
재현·이식한 것입니다. (바이너리는 이 머신 SDK `cangjie-official-1.0.5`로 재빌드)

## Sources on disk

| Repo path | Untitled origin | What was reproduced |
|-------------|-----------------|---------------------|
| `apps/asian_charset` | `magic_build/화웨이의 순수 창제…txt` | 범아시아 문자 enum/match 시뮬레이터 → **실제 실행** |
| `apps/http_server` | `CL4R1T4S-main/cangjie-tau-pangu/cj_http_server` | 순수 `std.net` HTTP/1.1 서버 |
| `apps/agent_lab` | `…/tau_cj` + `mock_pangu` | Tau 에이전트 루프 + FakeProvider |
| `lessons/` | awesome-cangjie / tutorial 계열 | beginner → hard 레슨 트리 |
| `extension/syntaxes/` | `cangjie-vscode-1.0.5/*.vsix` | 공식 TextMate grammar 재사용 |

## Upstream trees (reference, not vendored here)

- `Evacuated_C_Drive/.../cangjie_compiler` — 컴파일러 소스 (~39MB)
- `Evacuated_C_Drive/.../cangjie_runtime` — 런타임/stdlib (~35MB)
- `CJPLUK/sdk/cangjie-official-1.0.5/cangjie` — 이 Mac용 공식 CJNative SDK

## Verification (2026-07-22)

```text
cjc 1.0.5 (cjnative) aarch64-apple-darwin
cjpm build + run: asian_charset ✓  agent_lab ✓  playground ✓
cjpm build:       http_server ✓
```
