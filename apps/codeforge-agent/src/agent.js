'use strict';
/**
 * AgentSession — one conversation with the model.
 *
 * Loop: user message -> LLM -> (tool calls -> approval -> execute -> feed
 * results back to LLM)* -> final answer. Every step is streamed to the UI
 * as events through the onEvent callback.
 */
const crypto = require('node:crypto');
const { streamChat } = require('./llm');
const { TOOL_SCHEMAS, executeTool, isReadOnly } = require('./tools');

const MAX_STEPS = 24; // safety bound on tool round-trips

const SYSTEM_PROMPT = [
  '당신은 CodeForge Agent — 사용자의 작업 폴더 안에서 동작하는 코딩 에이전트입니다.',
  '규칙:',
  '1. 파일을 읽거나 수정하기 전에 반드시 read_file, list_dir, search_code로 현재 상태를 확인하세요.',
  '2. 경로는 항상 작업 폴더 루트 기준 상대경로로 작성하세요.',
  '3. 새 파일을 만들 때만 write_file을 쓰고, 기존 파일 수정은 edit_file을 쓰세요.',
  '4. 명령 실행은 꼭 필요할 때만 하고, 파괴적인 명령(git push --force, rm -rf 등)은 피하세요.',
  '5. 작업이 끝나면 변경 내용과 확인 방법을 간결히 요약하세요.',
  '6. 답변은 한국어로 작성하고, 코드는 마크다운 코드 블록으로 감싸세요.'
].join('\n');

class AgentSession {
  constructor(workspace, cfg, { onEvent }) {
    this.id = crypto.randomUUID();
    this.workspace = workspace;
    this.cfg = cfg;
    this.onEvent = onEvent;
    this.messages = [{ role: 'system', content: SYSTEM_PROMPT }];
    this.running = false;
    this._abortReq = null;
    this._pending = new Map(); // callId -> resolve
  }

  abort() {
    this.running = false;
    if (this._abortReq) this._abortReq.destroy();
    for (const [callId, resolve] of this._pending) {
      resolve(false);
      this._pending.delete(callId);
    }
  }

  /** User clicked approve/deny on a tool call. */
  resolveApproval(callId, approved) {
    const resolve = this._pending.get(callId);
    if (resolve) {
      this._pending.delete(callId);
      resolve(!!approved);
    }
  }

  /** Ask the user to approve a tool call; resolves true/false. */
  _requestApproval(toolCall) {
    return new Promise((resolve) => {
      this._pending.set(toolCall.id, resolve);
      this.onEvent({ type: 'approval_request', call: toolCall });
    });
  }

  async run(userText) {
    this.running = true;
    this.messages.push({ role: 'user', content: userText });
    this.onEvent({ type: 'user_message', text: userText });

    try {
      let step = 0;
      while (this.running && step < MAX_STEPS) {
        step++;
        const result = await this._callModel();
        if (!this.running) break;

        if (result.toolCalls.length > 0) {
          this.messages.push({
            role: 'assistant',
            content: result.content || null,
            tool_calls: result.toolCalls.map((tc) => ({
              id: tc.id,
              type: 'function',
              function: { name: tc.name, arguments: JSON.stringify(tc.arguments) }
            }))
          });

          for (const tc of result.toolCalls) {
            if (!this.running) break;
            await this._runTool(tc);
          }
          continue; // feed results back to the model
        }

        // plain answer — done
        this.messages.push({ role: 'assistant', content: result.content || '' });
        this.onEvent({ type: 'done', text: result.content || '' });
        return;
      }

      if (step >= MAX_STEPS && this.running) {
        this.onEvent({ type: 'error', message: '최대 단계 수(24)를 초과했습니다. 대화를 정리하고 다시 시도해 주세요.' });
      }
      this.onEvent({ type: 'stopped' });
    } finally {
      this.running = false;
    }
  }

  _callModel() {
    return new Promise((resolve, reject) => {
      this._abortReq = streamChat(
        this.cfg,
        this.messages,
        TOOL_SCHEMAS,
        {
          onDelta: (text) => {
            if (this.running) this.onEvent({ type: 'delta', text });
          },
          onDone: (result) => resolve(result),
          onError: (err) => reject(err)
        }
      );
    });
  }

  async _runTool(tc) {
    this.onEvent({ type: 'tool_start', call: this._publicCall(tc) });

    // Approval: read-only tools may skip the prompt if the user allowed it.
    const needsApproval = !(isReadOnly(tc.name) && this.cfg.autoApproveReadonly);
    let approved = true;
    if (needsApproval) {
      approved = await this._requestApproval(tc);
      this.onEvent({ type: 'approval_result', callId: tc.id, approved });
    }

    let output;
    if (!approved) {
      output = '사용자가 이 도구 실행을 거부했습니다.';
    } else {
      try {
        output = await executeTool(this.workspace, tc.name, tc.arguments);
      } catch (err) {
        output = '오류: ' + (err && err.message ? err.message : String(err));
      }
    }

    // Show result in UI (trimmed preview)
    const preview = typeof output === 'string' && output.length > 4000
      ? output.slice(0, 4000) + '\n...'
      : output;
    this.onEvent({ type: 'tool_result', callId: tc.id, approved, result: String(preview) });

    this.messages.push({ role: 'tool', tool_call_id: tc.id, content: String(output) });
  }

  _publicCall(tc) {
    // Don't leak huge file contents into the event stream twice; UI shows a summary.
    const args = { ...tc.arguments };
    for (const k of Object.keys(args)) {
      if (typeof args[k] === 'string' && args[k].length > 400) {
        args[k] = args[k].slice(0, 400) + `… (${args[k].length}자)`;
      }
    }
    return { id: tc.id, name: tc.name, arguments: args };
  }
}

module.exports = { AgentSession };
