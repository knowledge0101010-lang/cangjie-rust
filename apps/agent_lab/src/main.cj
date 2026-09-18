package agent_lab

/**
 * Tau 에이전트 루프 — 순수 창제 상용 랩.
 * 출처: /Volumes/Untitled/.../cangjie-tau-pangu/tau_cj
 * FakeProvider로 도구 1회 실행 후 종료하는 실재 데모.
 */

import std.collection.*

struct ToolCall {
    let id: String
    let name: String
    let argument: String

    public init(id: String, name: String, argument: String) {
        this.id = id
        this.name = name
        this.argument = argument
    }
}

struct ToolResult {
    let toolCallId: String
    let name: String
    let ok: Bool
    let content: String

    public init(toolCallId: String, name: String, ok: Bool, content: String) {
        this.toolCallId = toolCallId
        this.name = name
        this.ok = ok
        this.content = content
    }
}

enum Message {
    | UserMsg(String)
    | AssistantMsg(String, ArrayList<ToolCall>)
    | ToolMsg(ToolResult)
}

enum AgentEvent {
    | AgentStart
    | TurnStart(Int64)
    | MessageEnd(String)
    | ToolStart(ToolCall)
    | ToolEnd(ToolResult)
    | TurnEnd(Int64)
    | AgentEnd
}

class AgentTool {
    let name: String
    let description: String
    let executor: (ToolCall) -> ToolResult

    public init(name: String, description: String, executor: (ToolCall) -> ToolResult) {
        this.name = name
        this.description = description
        this.executor = executor
    }
}

interface ModelProvider {
    func streamResponse(messages: ArrayList<Message>): (String, ArrayList<ToolCall>)
}

class FakeProvider <: ModelProvider {
    let steps: ArrayList<(String, ArrayList<ToolCall>)>
    var idx: Int64 = 0

    public init(steps: ArrayList<(String, ArrayList<ToolCall>)>) {
        this.steps = steps
    }

    public func streamResponse(_: ArrayList<Message>): (String, ArrayList<ToolCall>) {
        if (idx >= steps.size) {
            return ("(stream ended)", ArrayList<ToolCall>())
        }
        let step = steps[idx]
        idx++
        step
    }
}

func runAgentLoop(
    provider: ModelProvider,
    messages: ArrayList<Message>,
    tools: ArrayList<AgentTool>,
    maxTurns: Int64,
    emit: (AgentEvent) -> Unit
): Unit {
    emit(AgentEvent.AgentStart)

    let toolByName = HashMap<String, AgentTool>()
    for (t in tools) {
        toolByName[t.name] = t
    }

    var turn: Int64 = 0
    while (turn < maxTurns) {
        turn++
        emit(AgentEvent.TurnStart(turn))

        let (text, calls) = provider.streamResponse(messages)
        messages.add(Message.AssistantMsg(text, calls))
        emit(AgentEvent.MessageEnd(text))

        if (calls.size == 0) {
            emit(AgentEvent.TurnEnd(turn))
            break
        }

        for (call in calls) {
            emit(AgentEvent.ToolStart(call))
            let result = match (toolByName.get(call.name)) {
                case Some(tool) => tool.executor(call)
                case None => ToolResult(call.id, call.name, false, "unknown tool: ${call.name}")
            }
            messages.add(Message.ToolMsg(result))
            emit(AgentEvent.ToolEnd(result))
        }
        emit(AgentEvent.TurnEnd(turn))
    }

    emit(AgentEvent.AgentEnd)
}

func emitEvent(ev: AgentEvent): Unit {
    match (ev) {
        case AgentStart => println("[event] agent_start")
        case TurnStart(n) => println("[event] turn_start #${n}")
        case MessageEnd(s) => println("[event] message: ${s}")
        case ToolStart(c) => println("[event] tool_start ${c.name}(${c.argument})")
        case ToolEnd(r) => println("[event] tool_end ok=${r.ok} → ${r.content}")
        case TurnEnd(n) => println("[event] turn_end #${n}")
        case AgentEnd => println("[event] agent_end")
    }
}

main(): Int64 {
    println("==================================================")
    println("  Cangjie Agent Lab (tau loop · commercial)")
    println("==================================================")

    let echo = AgentTool(
        "echo",
        "Echo argument back",
        { call => ToolResult(call.id, call.name, true, "ECHO:${call.argument}") }
    )

    let tools = ArrayList<AgentTool>()
    tools.add(echo)

    let call = ToolCall("call_1", "echo", "LIVE-CANGJIE-STUDIO")
    let calls = ArrayList<ToolCall>()
    calls.add(call)

    let steps = ArrayList<(String, ArrayList<ToolCall>)>()
    steps.add(("I'll echo a live proof token.", calls))
    steps.add(("Done — tool ran successfully.", ArrayList<ToolCall>()))

    let provider = FakeProvider(steps)
    let messages = ArrayList<Message>()
    messages.add(Message.UserMsg("Prove the Cangjie agent loop works."))

    runAgentLoop(provider, messages, tools, 8, emitEvent)

    println("OK — agent lab finished")
    0
}
