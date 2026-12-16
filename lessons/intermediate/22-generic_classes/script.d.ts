// ArkTS interface stub generated from Cangjie source signatures.
// Source: cangjie-forge/lessons/intermediate/22-generic_classes/script.cj
// Canonical binding: official ohos.ark_interop + @Interop[ArkTS] macro
// (bidirectional calls, .d.ts auto-generation). This stub mirrors that
// declaration surface locally; ArkTS execution is not-verified
// (no local DevEco/ArkTS toolchain; B-stage blocked on Mac mini).
// Boundary rule: no spawn+Future.get() across foreign ABI; async is bridge-owned.

export declare class Queue { /* members: see Cangjie source */ }
export declare function is_empty(): boolean;
export declare function is_full(): boolean;
export declare function add(value: T): void;
export declare function remove(): T;
export declare function main(): void;
