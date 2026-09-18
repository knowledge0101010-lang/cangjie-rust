# VSIX Security Report: OpenCJ/cangjie

- scanned: 2026-07-22
- displayName: Cangjie (OpenCJ)
- version: 0.3.0
- remote: true
- overall: **high**
- sha256 expected: `02c51337a94e6b78ea6ace3b38c27c04b5a7c6d2f12aa48cb65239150890899b`
- sha256 actual:   `02c51337a94e6b78ea6ace3b38c27c04b5a7c6d2f12aa48cb65239150890899b`
- sha256 match: true
- js_files(scanned): 9
- native_binaries: 5
- node_modules_files: 0

## Findings

| Severity | Rule | Detail |
|----------|------|--------|
| medium | `trust.unverified` | Open VSX verified=false |
| high | `trust.unrelated_publisher` | Open VSX unrelatedPublisher=true (namespace not owned by publisher). |
| medium | `trust.unofficial_publisher` | Publisher 'OpenCJ' is not Huawei official Cangjie publisher. |
| info | `integrity.sha256_ok` | SHA256 matches sibling file |
| medium | `native.binary` | Native/binary asset: /Users/gojunjang/Projects/cangjie-cursor/apps/vsix_security/.scan_work/unpack_OpenCJ_cangjie/extension/bin/dap_server-linux_x64 (ELF 64-bit LSB pie executable, x86-64, version 1 (SYSV), dynamically linked, interpreter /lib64/ld-linux-x86-64.so.2, for GNU/Linux 3.2.0, stripped) |
| medium | `native.binary` | Native/binary asset: /Users/gojunjang/Projects/cangjie-cursor/apps/vsix_security/.scan_work/unpack_OpenCJ_cangjie/extension/bin/dap_server-linux_aarch64 (ELF 64-bit LSB pie executable, ARM aarch64, version 1 (SYSV), dynamically linked, interpreter /lib/ld-linux-aarch64.so.1, for GNU/Linux 3.7.0, stripped) |
| medium | `native.binary` | Native/binary asset: /Users/gojunjang/Projects/cangjie-cursor/apps/vsix_security/.scan_work/unpack_OpenCJ_cangjie/extension/bin/dap_server-macos_aarch64 (Mach-O 64-bit executable arm64) |
| medium | `native.binary` | Native/binary asset: /Users/gojunjang/Projects/cangjie-cursor/apps/vsix_security/.scan_work/unpack_OpenCJ_cangjie/extension/bin/dap_server-macos_x64 (Mach-O 64-bit executable x86_64) |
| medium | `native.binary` | Native/binary asset: /Users/gojunjang/Projects/cangjie-cursor/apps/vsix_security/.scan_work/unpack_OpenCJ_cangjie/extension/bin/dap_server.exe (PE32+ executable (console) x86-64, for MS Windows) |
| info | `code.child_process` | child_process usage in /Users/gojunjang/Projects/cangjie-cursor/apps/vsix_security/.scan_work/unpack_OpenCJ_cangjie/extension/out/worker.js (expected for IDE tooling; review paths). |
| info | `scan.read_fail` | Could not read /Users/gojunjang/Projects/cangjie-cursor/apps/vsix_security/.scan_work/unpack_OpenCJ_cangjie/extension/out/extension.js: IllegalArgumentException: Invalid utf8 byte sequence. |

## Policy

- critical findings => fail-closed for install/package scripts
- Open VSX Cangjie listings are **not** Huawei official unless verified publisher
