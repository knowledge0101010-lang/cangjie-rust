// ArkTS interface stub generated from Cangjie source signatures.
// Source: cangjie-forge/apps/http_server/src/main.cj
// Canonical binding: official ohos.ark_interop + @Interop[ArkTS] macro
// (bidirectional calls, .d.ts auto-generation). This stub mirrors that
// declaration surface locally; ArkTS execution is not-verified
// (no local DevEco/ArkTS toolchain; B-stage blocked on Mac mini).
// Boundary rule: no spawn+Future.get() across foreign ABI; async is bridge-owned.

export declare function readRequestHeaders(r: InputStream): string;
export declare function parseRequestLine(headers: String): (String, String: Object): void;
export declare function httpResponse(status: string, contentType: string, body: string): string;
export declare function route(method: string, path: string): string;
export declare function serveOne(server: TcpServerSocket): void;
export declare function main(args: Array<string>): number;
