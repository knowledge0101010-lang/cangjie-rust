'use strict';
/**
 * End-to-end agent loop test with a mock OpenAI-compatible SSE server.
 * Flow verified: user msg -> model asks list_dir -> approval -> real
 * execution on a temp workspace -> result fed back -> final answer.
 * Run: node test/agent.e2e.js
 */
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const http = require('node:http');

const { Workspace } = require('../src/workspace');
const { AgentSession } = require('../src/agent');

let turn = 0;

function sse(res, obj) {
  res.write('data: ' + JSON.stringify(obj) + '\n\n');
}

function chunkDelta(res, delta, finish = null) {
  sse(res, { choices: [{ index: 0, delta, ...(finish ? { finish_reason: finish } : {}) }] });
}

const server = http.createServer((req, res) => {
  assert.strictEqual(req.url, '/v1/chat/completions', 'URL must be /v1/chat/completions');
  let body = '';
  req.on('data', (d) => { body += d; });
  req.on('end', () => {
    const parsed = JSON.parse(body);
    res.writeHead(200, {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache'
    });

    turn++;
    if (turn === 1) {
      // First turn: model decides to call list_dir
      assert.strictEqual(parsed.messages[0].role, 'system');
      assert.strictEqual(parsed.messages[parsed.messages.length - 1].content, '이 폴더 구조 알려줘');
      chunkDelta(res, { tool_calls: [{ index: 0, id: 'call_1', function: { name: 'list_dir', arguments: '' } }] });
      chunkDelta(res, { tool_calls: [{ index: 0, function: { arguments: '{"path":"."}' } }] });
      chunkDelta(res, {}, 'tool_calls');
    } else if (turn === 2) {
      // Second turn: tool result must be in the messages
      const toolMsg = parsed.messages.find((m) => m.role === 'tool');
      assert.ok(toolMsg, 'tool result message present');
      assert.ok(toolMsg.content.includes('hello.txt'), 'tool result lists hello.txt');
      assert.ok(Array.isArray(parsed.tools) && parsed.tools.length > 0, 'tools were sent');
      chunkDelta(res, { content: '폴더에는 hello.txt와' });
      chunkDelta(res, { content: ' sub/ 가 있습니다.' });
      chunkDelta(res, {}, 'stop');
    } else {
      chunkDelta(res, { content: 'unexpected' }, 'stop');
    }
    res.write('data: [DONE]\n\n');
    res.end();
  });
});

async function main() {
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const port = server.address().port;

  // workspace fixture
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'cfa-e2e-'));
  fs.writeFileSync(path.join(root, 'hello.txt'), 'hi\n');
  fs.mkdirSync(path.join(root, 'sub'));
  fs.writeFileSync(path.join(root, 'sub', 'a.js'), 'x\n');

  const events = [];
  const ws = new Workspace(root);
  const cfg = {
    apiBaseUrl: `http://127.0.0.1:${port}/v1`,
    apiKey: 'test-key',
    model: 'mock-model',
    temperature: 0.1,
    maxTokens: 1024,
    autoApproveReadonly: false // force the approval path
  };

  const session = new AgentSession(ws, cfg, { onEvent: (ev) => events.push(ev) });

  // auto-answer approvals after a short delay (simulates user clicking 승인)
  const timer = setInterval(() => {
    for (const ev of events) {
      if (ev.type === 'approval_request' && !ev._answered) {
        ev._answered = true;
        session.resolveApproval(ev.call.id, true);
      }
    }
  }, 20);

  await session.run('이 폴더 구조 알려줘');
  clearInterval(timer);

  // --- assertions on the event stream ---
  const types = events.map((e) => e.type);
  assert.ok(types.includes('user_message'), 'user_message event');
  assert.ok(types.includes('tool_start'), 'tool_start event');
  assert.ok(types.includes('approval_request'), 'approval_request event');
  assert.ok(types.includes('approval_result'), 'approval_result event');
  assert.ok(types.includes('tool_result'), 'tool_result event');
  assert.ok(types.includes('done'), 'done event');
  const doneEv = events.find((e) => e.type === 'done');
  assert.strictEqual(doneEv.text, '폴더에는 hello.txt와 sub/ 가 있습니다.');

  // tool_result content should contain the real listing
  const tr = events.find((e) => e.type === 'tool_result');
  assert.ok(tr.result.includes('hello.txt'), 'tool executed for real');

  fs.rmSync(root, { recursive: true, force: true });
  server.close();
  console.log('AGENT E2E: ALL PASS');
  console.log('event sequence:', types.join(' -> '));
}

main().catch((err) => {
  console.error('E2E FAILURE:', err);
  process.exit(1);
});
