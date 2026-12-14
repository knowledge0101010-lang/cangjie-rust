#!/usr/bin/env bash
# Install / package the 仓颉编程语言 (Cangjie) Cursor extension.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
EXT="$ROOT/extension"

cd "$EXT"
# Reproducible install from the lockfile; never run dependency lifecycle scripts.
npm ci --ignore-scripts
npm run compile

if command -v cursor >/dev/null 2>&1; then
  CODE=cursor
elif command -v code >/dev/null 2>&1; then
  CODE=code
else
  CODE=""
fi

./node_modules/.bin/vsce package --no-dependencies
VSIX=$(find "$EXT" -maxdepth 1 -name 'cangjie-*.vsix' -print | sort | tail -1)
[[ -n "$VSIX" ]] || { echo "VSIX packaging produced no file" >&2; exit 1; }
echo "Built: $VSIX"

if [[ -n "$CODE" ]]; then
  "$CODE" --install-extension "$VSIX" --force
  echo "Installed into $CODE. Reload the window to activate."
else
  echo "cursor/code CLI not found. Install manually: Extensions → Install from VSIX → $VSIX"
fi
