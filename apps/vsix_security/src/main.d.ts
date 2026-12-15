// ArkTS interface stub generated from Cangjie source signatures.
// Source: cangjie-forge/apps/vsix_security/src/main.cj
// Canonical binding: official ohos.ark_interop + @Interop[ArkTS] macro
// (bidirectional calls, .d.ts auto-generation). This stub mirrors that
// declaration surface locally; ArkTS execution is not-verified
// (no local DevEco/ArkTS toolchain; B-stage blocked on Mac mini).
// Boundary rule: no spawn+Future.get() across foreign ABI; async is bridge-owned.

export declare class Severity { /* members: see Cangjie source */ }
export declare function severityLabel(s: Severity): string;
export declare function severityRank(s: Severity): number;
export declare class Finding { /* members: see Cangjie source */ }
export declare class ScanTarget { /* members: see Cangjie source */ }
export declare function bytesToString(bs: Array<number>): string;
export declare function isAsciiSpaceByte(c: number): boolean;
export declare function trimAscii(s: string): string;
export declare function countSubstring(hay: string, needle: string): number;
export declare function endsWith(s: string, suffix: string): boolean;
export declare function startsWith(s: string, prefix: string): boolean;
export declare function runOut(cmd: string, args: Array<String>): (Int64, String: Object, String: Object): void;
export declare function runOk(cmd: string, args: Array<string>): boolean;
export declare function bytesToAsciiSafe(bs: Array<number>): string;
export declare function readTextFile(path: string): string;
export declare function readScanText(path: string): string;
export declare function writeTextFile(path: string, content: string): void;
export declare function ensureDir(path: string): void;
export declare function sha256File(path: string): string;
export declare function downloadUrl(url: string, dest: string): boolean;
export declare function unzipTo(vsix: string, dest: string): boolean;
export declare function jsonBoolField(json: string, key: string): ?Bool;
export declare function jsonStringField(json: string, key: string): string;
export declare function collectFiles(root: string, out: Array<string>): void;
export declare function isJsLike(path: string): boolean;
export declare function isNativeBinary(path: string): boolean;
export declare function fileMagic(path: string): string;
export declare function escapeJson(s: string): string;
export declare function maxSeverity(findings: Array<Finding>): Severity;
export declare function countBySeverity(findings: Array<Finding>, s: Severity): number;
export declare function analyzeManifest(pkgJson: string, findings: ArrayList<Finding>): (String, String: Object): void;
export declare function analyzeRegistryMeta(metaJson: string, findings: Array<Finding>): void;
export declare function relUnderExtension(path: string): string;
export declare function analyzeJsContent(path: string, content: string, findings: Array<Finding>): void;
export declare function scanUnpacked(root: string, findings: ArrayList<Finding>): (Int64, Int64: Object, Int64: Object): void;
export declare function printSummary(target: ScanTarget, findings: Array<Finding>, hashOk: boolean): void;
export declare function fetchOpenVsx(namespace: string, name: string, workRoot: String): (String, String: Object, String: Object): void;
export declare function defaultPresets(): Array<ScanTarget>;
export declare function expandArgTokens(raw: Array<string>): Array<string>;
export declare function parseArgs(args: Array<String>): (ArrayList<ScanTarget>, Bool: Object, Bool: Object): void;
export declare function main(args: Array<string>): number;
