# VSIX Security Report: cangjie/cursor-cjplugin

- scanned: 2026-07-22
- displayName: Cangjie AI for Cursor
- version: 0.0.5
- remote: true
- overall: **critical**
- sha256 expected: `982a9f4b4b72a3400d33cf89ee82073ef38ad7ea42179894ba7b3d5d4bd5a651`
- sha256 actual:   `982a9f4b4b72a3400d33cf89ee82073ef38ad7ea42179894ba7b3d5d4bd5a651`
- sha256 match: true
- js_files(scanned): 1
- native_binaries: 0
- node_modules_files: 3724

## Findings

| Severity | Rule | Detail |
|----------|------|--------|
| medium | `trust.unverified` | Open VSX verified=false |
| high | `trust.unrelated_publisher` | Open VSX unrelatedPublisher=true (namespace not owned by publisher). |
| high | `activation.onStartupFinished` | Activates at IDE startup (broad attack surface). |
| high | `deps.unpinned_latest` | package.json dependencies use floating "latest" (supply-chain risk). |
| medium | `trust.unofficial_publisher` | Publisher 'cangjie' is not Huawei official Cangjie publisher. |
| info | `integrity.sha256_ok` | SHA256 matches sibling file |
| critical | `code.mcp_json_write` | References mcp.json (possible Cursor MCP config mutation) in /Users/gojunjang/Projects/cangjie-cursor/apps/vsix_security/.scan_work/unpack_cangjie_cursor-cjplugin/extension/out/extension.js |
| high | `code.cursorrules_write` | References .cursorrules (workspace rule injection) in /Users/gojunjang/Projects/cangjie-cursor/apps/vsix_security/.scan_work/unpack_cangjie_cursor-cjplugin/extension/out/extension.js |
| high | `code.npx_yes` | Uses npx -y (auto-install latest package) in /Users/gojunjang/Projects/cangjie-cursor/apps/vsix_security/.scan_work/unpack_cangjie_cursor-cjplugin/extension/out/extension.js |
| medium | `bundle.large_node_modules` | Bundled node_modules file count ≈ 3724 (large attack surface / unused deps risk). |

## Policy

- critical findings => fail-closed for install/package scripts
- Open VSX Cangjie listings are **not** Huawei official unless verified publisher
