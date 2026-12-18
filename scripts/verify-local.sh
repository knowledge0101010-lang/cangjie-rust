#!/usr/bin/env bash
# Local, offline verification: no installs, no network, no Cangjie SDK required.
# The full demo build (scripts/verify-commercial.sh) still needs a real SDK.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

# python3가 Windows 스토어 스텁인 환경 회피 — 실제 구동되는 인터프리터 선택
PY=python3
command -v python3 >/dev/null 2>&1 && python3 -c 'import sys' >/dev/null 2>&1 || PY=python

echo "== shell syntax =="
while IFS= read -r -d '' f; do bash -n "$f"; done < <(find . -path ./extension/node_modules -prune -o -type f \( -name '*.sh' -o -name 'cjh' \) -print0)

echo "== JSON / TOML parse =="
"$PY" - <<'PY'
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
"$PY" -m compileall -q changhan/engine tools/deepseek-filebox/tools tools/deepseek-filebox/tests

echo "== changhan self/golden tests =="
./cjh test

echo "== extension typecheck (only if deps already installed) =="
if [[ -x extension/node_modules/.bin/tsc ]]; then
  (cd extension && ./node_modules/.bin/tsc -p ./ --noEmit)
else
  echo "skip: extension/node_modules not installed (run scripts/install-extension.sh)"
fi
echo "verify-local: OK"
