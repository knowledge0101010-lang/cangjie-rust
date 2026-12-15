// ArkTS interface stub generated from Cangjie source signatures.
// Source: cangjie-forge/apps/asian_charset/src/main.cj
// Canonical binding: official ohos.ark_interop + @Interop[ArkTS] macro
// (bidirectional calls, .d.ts auto-generation). This stub mirrors that
// declaration surface locally; ArkTS execution is not-verified
// (no local DevEco/ArkTS toolchain; B-stage blocked on Mac mini).
// Boundary rule: no spawn+Future.get() across foreign ABI; async is bridge-owned.

export declare class ChineseVariant { /* members: see Cangjie source */ }
export declare class JapaneseStyle { /* members: see Cangjie source */ }
export declare class MinorityScript { /* members: see Cangjie source */ }
export declare class PhoneticScript { /* members: see Cangjie source */ }
export declare class CharacterRegion { /* members: see Cangjie source */ }
export declare class AsianCharacter { /* members: see Cangjie source */ }
export declare function analyze(region: CharacterRegion): string;
export declare function buildDatabase(): Array<AsianCharacter>;
export declare function countByRegion(db: Array<AsianCharacter>): (Int64, Int64: Object, Int64: Object, Int64: Object): void;
export declare function main(): number;
