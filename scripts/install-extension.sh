#!/usr/bin/env bash
# Install / package the 仓颉编程语言 (Cangjie) Cursor extension.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
EXT="$ROOT/extension"

cd "$EXT"
npm install
npm run compile

if command -v cursor >/dev/null 2>&1; then
  CODE=cursor
elif command -v code >/dev/null 2>&1; then
  CODE=code
else
  CODE=""
fi

npx vsce package --no-dependencies
VSIX=$(ls -1 "$EXT"/cangjie-*.vsix | sort | tail -1)
echo "Built: $VSIX"

if [[ -n "$CODE" ]]; then
  "$CODE" --install-extension "$VSIX" --force
  echo "Installed into $CODE. Reload the window to activate."
else
  echo "cursor/code CLI not found. Install manually: Extensions → Install from VSIX → $VSIX"
fi
