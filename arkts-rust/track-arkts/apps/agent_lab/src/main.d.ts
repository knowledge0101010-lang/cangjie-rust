// ArkTS interface stub generated from Cangjie source signatures.
// Source: cangjie-forge/apps/agent_lab/src/main.cj
// Canonical binding: official ohos.ark_interop + @Interop[ArkTS] macro
// (bidirectional calls, .d.ts auto-generation). This stub mirrors that
// declaration surface locally; ArkTS execution is not-verified
// (no local DevEco/ArkTS toolchain; B-stage blocked on Mac mini).
// Boundary rule: no spawn+Future.get() across foreign ABI; async is bridge-owned.

export declare class ToolCall { /* members: see Cangjie source */ }
export declare class ToolResult { /* members: see Cangjie source */ }
export declare class Message { /* members: see Cangjie source */ }
export declare class AgentEvent { /* members: see Cangjie source */ }
export declare class AgentTool { /* members: see Cangjie source */ }
export declare interface ModelProvider { /* members: see Cangjie source */ }
export declare function streamResponse(messages: ArrayList<Message>): (String, ArrayList<ToolCall>: Object): void;
export declare class FakeProvider { /* members: see Cangjie source */ }
export declare function streamResponse(_: ArrayList<Message>): (String, ArrayList<ToolCall>: Object): void;
export declare function emitEvent(ev: AgentEvent): void;
export declare function main(): number;
