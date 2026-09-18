#!/usr/bin/env bash
# Build & run all commercial 仓颉编程语言 demos (except long-running HTTP).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SDK="${CANGJIE_HOME:-$HOME/Projects/CJPLUK/sdk/cangjie-official-1.0.5/cangjie}"
export CANGJIE_HOME="$SDK"
export PATH="$SDK/bin:$SDK/tools/bin:$PATH"
export DYLD_LIBRARY_PATH="$SDK/runtime/lib/darwin_aarch64_cjnative:$SDK/tools/lib:${DYLD_LIBRARY_PATH:-}"
export SDKROOT="${SDKROOT:-$(xcrun --sdk macosx --show-sdk-path 2>/dev/null || true)}"

cjc --version
for app in playground asian_charset agent_lab http_server; do
  if [[ "$app" == "playground" ]]; then
    dir="$ROOT/playground"
  else
    dir="$ROOT/apps/$app"
  fi
  echo "==== $app ===="
  (cd "$dir" && cjpm build)
  if [[ "$app" != "http_server" ]]; then
    (cd "$dir" && cjpm run)
  else
    echo "(http_server built — run manually: cjpm run  # :18080)"
  fi
done
echo "ALL OK"
