// ArkTS interface stub generated from Cangjie source signatures.
// Source: cangjie-forge/lessons/intermediate/20-function_type/script.cj
// Canonical binding: official ohos.ark_interop + @Interop[ArkTS] macro
// (bidirectional calls, .d.ts auto-generation). This stub mirrors that
// declaration surface locally; ArkTS execution is not-verified
// (no local DevEco/ArkTS toolchain; B-stage blocked on Mac mini).
// Boundary rule: no spawn+Future.get() across foreign ABI; async is bridge-owned.

export declare function map(function: (Int64) -> Int64, arr: Array<number>): void;
export declare function filter<T>(function: (T) -> Bool, arr: Array<T>): Array<T>;
export declare function main(): void;
