// ArkTS interface stub generated from Cangjie source signatures.
// Source: cangjie-forge/playground/src/main.cj
// Canonical binding: official ohos.ark_interop + @Interop[ArkTS] macro
// (bidirectional calls, .d.ts auto-generation). This stub mirrors that
// declaration surface locally; ArkTS execution is not-verified
// (no local DevEco/ArkTS toolchain; B-stage blocked on Mac mini).
// Boundary rule: no spawn+Future.get() across foreign ABI; async is bridge-owned.

export declare function main(): number;
export declare function greet(who: string): string;
export declare function sum(xs: Array<number>): number;
