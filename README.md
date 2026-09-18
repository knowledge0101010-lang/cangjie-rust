# 仓颉编程语言 (Cangjie) — Cursor

Huawei **official** [仓颉编程语言](https://cangjie-lang.cn/) support for Cursor.

## SDK 프로필

| 프로필 | 경로 | 용도 |
|--------|------|------|
| **official (정본)** | `…/CJPLUK/sdk/cangjie-official-1.0.5/cangjie` | 일상 코딩 · cjpm · LSP |
| cjpluk-eh (실험) | `…/CJPLUK/sdk/cangjie-eh-beta/README.md` | Effect handlers만 (바이너리 제거됨) |

## 기능

| 기능 | 설명 |
|------|------|
| 문법 강조 | 공식 TextMate (`.cj`) |
| LSP | `LSPServer` |
| Build / Run / Test / Lint | `cjpm` + `cjlint` (`SDKROOT` 자동) |
| Format | `cjfmt` |
| SDK Doctor | 버전·공식/실험 판별·링크 스모크 |
| Playground / demos | `playground/`, `apps/` |
| Gapfill | `packages/cj_gapfill/` (`spawn`+sync) |

## 환경

```bash
export CANGJIE_HOME="$HOME/Projects/CJPLUK/sdk/cangjie-official-1.0.5/cangjie"
export PATH="$CANGJIE_HOME/bin:$CANGJIE_HOME/tools/bin:$PATH"
export SDKROOT="$(xcrun --sdk macosx --show-sdk-path)"
source "$CANGJIE_HOME/envsetup.sh"
cjc --version   # 1.0.5
```

```json
{
  "cangjieCursor.sdkPath": "/Users/gojunjang/Projects/CJPLUK/sdk/cangjie-official-1.0.5/cangjie"
}
```

## 설치

```bash
cd ~/Projects/cangjie-cursor
bash scripts/install-extension.sh
# 또는 F5 → Launch 仓颉编程语言 Extension
```

문서: [cangjie-lang.cn](https://cangjie-lang.cn/) · Context7 `/websites/cangjie-lang_cn_1_0_0`
