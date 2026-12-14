#!/usr/bin/env bash
# Local, offline verification: no installs, no network, no Cangjie SDK required.
# The full demo build (scripts/verify-commercial.sh) still needs a real SDK.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "== shell syntax =="
while IFS= read -r -d '' f; do bash -n "$f"; done < <(find . -path ./extension/node_modules -prune -o -type f \( -name '*.sh' -o -name 'cjh' \) -print0)

echo "== JSON / TOML parse =="
python3 - <<'PY'
import json, pathlib, tomllib
root = pathlib.Path(".")
for p in sorted(root.rglob("*.json")):
    if "node_modules" in p.parts:
        continue
    # VS Code language-configuration files are JSONC (comments/trailing commas).
    if p.name == "language-configuration.json":
        continue
    json.loads(p.read_text(encoding="utf-8"))
for p in sorted(root.rglob("*.toml")):
    if "node_modules" in p.parts:
        continue
    tomllib.loads(p.read_text(encoding="utf-8"))
print("json/toml ok")
PY

echo "== python compile =="
python3 -m compileall -q changhan/engine tools/deepseek-filebox/tools tools/deepseek-filebox/tests

echo "== changhan self/golden tests =="
./cjh test

echo "== extension typecheck (only if deps already installed) =="
if [[ -x extension/node_modules/.bin/tsc ]]; then
  (cd extension && ./node_modules/.bin/tsc -p ./ --noEmit)
else
  echo "skip: extension/node_modules not installed (run scripts/install-extension.sh)"
fi
echo "verify-local: OK"
