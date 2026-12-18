'use strict';
/**
 * Minimal OpenAI-compatible chat-completions client with streaming.
 * Works with Mistral API, OpenAI, and most self-hosted servers
 * (vLLM, Ollama's /v1 endpoint, LM Studio, ...).
 */
const https = require('node:https');
const http = require('node:http');
const { URL } = require('node:url');

/**
 * Stream a chat completion.
 * @param {object} cfg { apiBaseUrl, apiKey, model, temperature, maxTokens }
 * @param {Array} messages  OpenAI-format messages
 * @param {Array} tools     OpenAI-format tool schemas (may be empty)
 * @param {object} handlers { onDelta(text), onToolCallStart(), onDone(result), onError(err) }
 */
function streamChat(cfg, messages, tools, handlers) {
  const base = cfg.apiBaseUrl.replace(/\/+$/, '');
  const url = new URL(base + '/chat/completions');

  const body = JSON.stringify({
    model: cfg.model,
    messages,
    temperature: cfg.temperature ?? 0.2,
    max_tokens: cfg.maxTokens ?? 4096,
    stream: true,
    ...(tools && tools.length ? { tools, tool_choice: 'auto' } : {})
  });

  const isHttps = url.protocol === 'https:';
  const lib = isHttps ? https : http;

  const req = lib.request(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': 'Bearer ' + cfg.apiKey,
      'Accept': 'text/event-stream'
    },
    timeout: 300000
  }, (res) => {
    if (res.statusCode < 200 || res.statusCode >= 300) {
      let errBuf = '';
      res.on('data', (d) => { errBuf += d; });
      res.on('end', () => {
        handlers.onError(new Error(`API 오류 (${res.statusCode}): ${errBuf.slice(0, 500)}`));
      });
      return;
    }

    let buffer = '';
    let toolCalls = {}; // index -> { id, name, arguments }
    let content = '';
    let finishReason = null;

    res.setEncoding('utf8');
    res.on('data', (chunk) => {
      buffer += chunk;
      let idx;
      while ((idx = buffer.indexOf('\n')) !== -1) {
        let line = buffer.slice(0, idx).trim();
        buffer = buffer.slice(idx + 1);
        if (!line.startsWith('data:')) continue;
        const data = line.slice(5).trim();
        if (data === '[DONE]') continue;
        let parsed;
        try { parsed = JSON.parse(data); } catch { continue; }
        const delta = parsed.choices && parsed.choices[0] && parsed.choices[0].delta;
        if (!delta) continue;
        if (delta.content) {
          content += delta.content;
          handlers.onDelta(delta.content);
        }
        if (delta.tool_calls) {
          for (const tc of delta.tool_calls) {
            const i = tc.index ?? 0;
            if (!toolCalls[i]) toolCalls[i] = { id: '', name: '', arguments: '' };
            if (tc.id) toolCalls[i].id = tc.id;
            if (tc.function) {
              if (tc.function.name) toolCalls[i].name += tc.function.name;
              if (tc.function.arguments) toolCalls[i].arguments += tc.function.arguments;
            }
          }
        }
        if (parsed.choices[0].finish_reason) {
          finishReason = parsed.choices[0].finish_reason;
        }
      }
    });

    res.on('end', () => {
      const calls = Object.keys(toolCalls).sort((a, b) => a - b)
        .map((k) => {
          const tc = toolCalls[k];
          let args = {};
          try { args = JSON.parse(tc.arguments || '{}'); } catch { args = { _raw: tc.arguments }; }
          return { id: tc.id, name: tc.name, arguments: args };
        });
      handlers.onDone({ content, toolCalls: calls, finishReason });
    });

    res.on('error', (e) => handlers.onError(e));
  });

  req.on('timeout', () => {
    req.destroy(new Error('API 요청 시간 초과(300초)'));
  });
  req.on('error', (e) => handlers.onError(e));
  req.write(body);
  req.end();
  return req;
}

module.exports = { streamChat };
