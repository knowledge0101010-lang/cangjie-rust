// ArkTS interface stub generated from Cangjie source signatures.
// Source: cangjie-forge/lessons/intermediate/09-iterators/script.cj
// Canonical binding: official ohos.ark_interop + @Interop[ArkTS] macro
// (bidirectional calls, .d.ts auto-generation). This stub mirrors that
// declaration surface locally; ArkTS execution is not-verified
// (no local DevEco/ArkTS toolchain; B-stage blocked on Mac mini).
// Boundary rule: no spawn+Future.get() across foreign ABI; async is bridge-owned.

export declare class MyArray { /* members: see Cangjie source */ }
export declare function iterator(): Iterator<Int64>;
export declare class MyArrayIter { /* members: see Cangjie source */ }
export declare function next(): number | null;
export declare function main(): void;
