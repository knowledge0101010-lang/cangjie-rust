// ArkTS interface stub generated from Cangjie source signatures.
// Source: cangjie-forge/lessons/intermediate/04-Function_Overloading/script.cj
// Canonical binding: official ohos.ark_interop + @Interop[ArkTS] macro
// (bidirectional calls, .d.ts auto-generation). This stub mirrors that
// declaration surface locally; ArkTS execution is not-verified
// (no local DevEco/ArkTS toolchain; B-stage blocked on Mac mini).
// Boundary rule: no spawn+Future.get() across foreign ABI; async is bridge-owned.

export declare class C { /* members: see Cangjie source */ }
export declare function main(): void;
export declare function f(a: number): number;
export declare function f(a: number): number;
export declare function f(a: number, b: number): number;
export declare function f2(arr: Array<number>): void;
export declare function f2(a: number): void;
export declare function outer(): void;
export declare function g(a: Sub): void;
export declare function inner(): void;
export declare function g(a: Base): void;
export declare class Base { /* members: see Cangjie source */ }
export declare class Sub { /* members: see Cangjie source */ }
export declare function outer(): void;
export declare function g(a: Sub): void;
export declare function inner(): void;
export declare function g(a: Base): void;
