'use strict';
/* CodeForge Agent — renderer logic (original implementation) */

/* ---------------- tiny markdown renderer ---------------- */
function renderMarkdown(src) {
  const esc = (s) => s
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  const lines = String(src || '').split('\n');
  let html = '';
  let inCode = false;
  let codeLang = '';
  let codeBuf = [];
  let listType = null; // 'ul' | 'ol'

  const closeList = () => {
    if (listType) { html += `</${listType}>`; listType = null; }
  };

  const inline = (text) => {
    let t = esc(text);
    t = t.replace(/`([^`]+)`/g, '<code>$1</code>');
    t = t.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    t = t.replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>');
    t = t.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g,
      '<a href="$2" onclick="return false" data-ext="$2">$1</a>');
    return t;
  };

  for (const line of lines) {
    const fence = /^\s*```(\w*)/.exec(line);
    if (fence) {
      if (inCode) {
        html += `<pre><code>${esc(codeBuf.join('\n'))}</code></pre>`;
        codeBuf = [];
        inCode = false;
      } else {
        closeList();
        inCode = true;
        codeLang = fence[1];
      }
      continue;
    }
    if (inCode) { codeBuf.push(line); continue; }

    const h = /^(#{1,4})\s+(.*)$/.exec(line);
    if (h) {
      closeList();
      const level = Math.min(h[1].length + 1, 4);
      html += `<h${level}>${inline(h[2])}</h${level}>`;
      continue;
    }
    const ul = /^\s*[-*•]\s+(.*)$/.exec(line);
    const ol = /^\s*(\d+)[.)]\s+(.*)$/.exec(line);
    if (ul) {
      if (listType !== 'ul') { closeList(); html += '<ul>'; listType = 'ul'; }
      html += `<li>${inline(ul[1])}</li>`;
      continue;
    }
    if (ol) {
      if (listType !== 'ol') { closeList(); html += '<ol>'; listType = 'ol'; }
      html += `<li>${inline(ol[2])}</li>`;
      continue;
    }
    if (/^\s*$/.test(line)) { closeList(); continue; }
    if (/^\s*(---|\*\*\*)\s*$/.test(line)) { closeList(); html += '<hr>'; continue; }
    closeList();
    html += `<p>${inline(line)}</p>`;
  }
  if (inCode) html += `<pre><code>${esc(codeBuf.join('\n'))}</code></pre>`;
  closeList();
  return html;
}

/* ---------------- element helpers ---------------- */
const $ = (sel) => document.querySelector(sel);

const el = (tag, cls, text) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
};

/* ---------------- state ---------------- */
let running = false;
let assistantDraft = null;   // { bubbleNode, text }
const toolCards = new Map();  // callId -> { card, bodyNode, statusNode }

/* ---------------- chat rendering ---------------- */
function scrollChat(smooth = true) {
  const scroller = $('#chat-scroll');
  scroller.scrollTo({ top: scroller.scrollHeight, behavior: smooth ? 'smooth' : 'auto' });
}

function hideWelcome() {
  $('#chat-empty').style.display = 'none';
}

function addUserMessage(text) {
  hideWelcome();
  const msg = el('div', 'msg user');
  const who = el('div', 'who', 'You');
  const bubble = el('div', 'bubble');
  bubble.textContent = text;
  msg.append(who, bubble);
  $('#chat-log').appendChild(msg);
  scrollChat();
}

function startAssistant() {
  const msg = el('div', 'msg assistant');
  const who = el('div', 'who', 'CodeForge Agent');
  const bubble = el('div', 'bubble');
  const cursor = el('span', 'cursor-blink');
  bubble.appendChild(cursor);
  msg.append(who, bubble);
  $('#chat-log').appendChild(msg);
  assistantDraft = { bubbleNode: bubble, text: '' };
  scrollChat();
  return assistantDraft;
}

function appendDelta(text) {
  if (!assistantDraft) startAssistant();
  assistantDraft.text += text;
  assistantDraft.bubbleNode.innerHTML = renderMarkdown(assistantDraft.text);
  const cursor = el('span', 'cursor-blink');
  assistantDraft.bubbleNode.appendChild(cursor);
  scrollChat(false);
}

function finishAssistant() {
  if (!assistantDraft) return;
  assistantDraft.bubbleNode.innerHTML = renderMarkdown(assistantDraft.text);
  assistantDraft = null;
  scrollChat();
}

/* ---------------- tool cards ---------------- */
const TOOL_LABELS = {
  read_file: '파일 읽기',
  write_file: '파일 쓰기',
  edit_file: '파일 편집',
  list_dir: '폴더 목록',
  search_code: '코드 검색',
  run_command: '명령 실행'
};

function makeToolCard(call) {
  const card = el('div', 'tool-card');

  const head = el('div', 'tool-head');
  const chevron = el('span', 'chevron', '▼');
  const name = el('span', 'tool-name', TOOL_LABELS[call.name] || call.name);
  const desc = el('span', 'tool-desc', summarizeArgs(call));
  const status = el('span', 'tool-status pending', '실행 중…');
  head.append(chevron, name, desc, status);

  const body = el('div', 'tool-body', prettyArgs(call));
  body.style.display = 'none';

  head.addEventListener('click', (e) => {
    if (e.target.closest('button')) return;
    const open = body.style.display !== 'none';
    body.style.display = open ? 'none' : 'block';
    chevron.textContent = open ? '▼' : '▲';
  });

  card.append(head, body);
  $('#chat-log').appendChild(card);
  toolCards.set(call.id, { card, bodyNode: body, statusNode: status, head });
  scrollChat();
  return card;
}

function summarizeArgs(call) {
  const a = call.arguments || {};
  if (a.path) return a.path;
  if (a.pattern) return '"' + a.pattern + '"' + (a.glob ? ` (${a.glob})` : '');
  if (a.command) return a.command;
  return '';
}

function prettyArgs(call) {
  try {
    return JSON.stringify(call.arguments, null, 2);
  } catch {
    return String(call.arguments);
  }
}

function setApprovalUI(call) {
  const entry = toolCards.get(call.id);
  if (!entry) return;
  entry.statusNode.textContent = '승인 대기';
  entry.statusNode.className = 'tool-status pending';

  const actions = el('div', 'tool-actions');
  const ok = el('button', 'approve', '승인');
  const no = el('button', 'deny', '거부');
  ok.addEventListener('click', () => {
    actions.remove();
    window.agentApp.approveTool(call.id, true);
  });
  no.addEventListener('click', () => {
    actions.remove();
    window.agentApp.approveTool(call.id, false);
  });
  actions.append(ok, no);
  entry.card.appendChild(actions);
  scrollChat();
}

function resolveApprovalUI(callId, approved) {
  const entry = toolCards.get(callId);
  if (!entry) return;
  entry.statusNode.textContent = approved ? '승인됨' : '거부됨';
  entry.statusNode.className = 'tool-status ' + (approved ? 'ok' : 'denied');
}

function finishToolUI(callId, result) {
  const entry = toolCards.get(callId);
  if (!entry) return;
  if (entry.statusNode.textContent === '실행 중…' || entry.statusNode.textContent === '승인됨') {
    entry.statusNode.textContent = '완료';
    entry.statusNode.className = 'tool-status ok';
  }
  entry.bodyNode.textContent = result || '(결과 없음)';
  entry.bodyNode.style.display = 'block';
  scrollChat();
}

function showError(message) {
  hideWelcome();
  const card = el('div', 'error-card', message);
  $('#chat-log').appendChild(card);
  scrollChat();
}

/* ---------------- file tree ---------------- */
let treeData = [];

function renderTree(entries) {
  const box = $('#file-tree');
  box.textContent = '';
  if (!entries || entries.length === 0) {
    box.appendChild(el('div', 'empty-hint', '(빈 폴더)'));
    return;
  }
  for (const item of entries) {
    const row = el('div', 'tree-item' + (item.type === 'file' ? ' file' : ''));
    row.style.paddingLeft = (8 + item.depth * 12) + 'px';
    const icon = el('span', 'icon', item.type === 'dir' ? '📁' : '📄');
    const name = el('span', 'name', item.name);
    row.append(icon, name);
    if (item.type === 'file') {
      row.addEventListener('click', () => openPreview(item.path, row));
    }
    box.appendChild(row);
  }
}

async function openPreview(relPath, row) {
  document.querySelectorAll('.tree-item.open').forEach((n) => n.classList.remove('open'));
  row.classList.add('open');
  try {
    const res = await window.agentApp.readWorkspaceFile(relPath);
    $('#preview-title').textContent = relPath;
    $('#preview-body').textContent = res.truncated
      ? res.content + '\n\n… (파일이 크아서 일부만 표시됩니다)'
      : res.content;
    $('#preview').classList.remove('hidden');
  } catch (err) {
    $('#preview-title').textContent = relPath;
    $('#preview-body').textContent = '읽을 수 없습니다: ' + (err.message || err);
    $('#preview').classList.remove('hidden');
  }
}

/* ---------------- status ---------------- */
function setStatus(text, isRunning = false) {
  const node = $('#status-text');
  node.textContent = text || '';
  node.className = isRunning ? 'running' : '';
  running = isRunning;
  $('#btn-send').classList.toggle('hidden', isRunning);
  $('#btn-stop').classList.toggle('hidden', !isRunning);
  $('#input').disabled = isRunning;
}

/* ---------------- agent event stream ---------------- */
function handleEvent(ev) {
  switch (ev.type) {
    case 'user_message':
      addUserMessage(ev.text);
      break;
    case 'delta':
      appendDelta(ev.text);
      break;
    case 'tool_start': {
      finishAssistant();
      makeToolCard(ev.call);
      break;
    }
    case 'approval_request':
      setApprovalUI(ev.call);
      setStatus('도구 실행 승인 대기…', true);
      break;
    case 'approval_result':
      resolveApprovalUI(ev.callId, ev.approved);
      setStatus('실행 중…', true);
      break;
    case 'tool_result':
      finishToolUI(ev.callId, ev.result);
      break;
    case 'done':
      finishAssistant();
      setStatus('완료', false);
      break;
    case 'stopped':
      finishAssistant();
      setStatus('중단됨', false);
      break;
    case 'error':
      finishAssistant();
      showError(ev.message);
      setStatus('오류', false);
      break;
  }
}

/* ---------------- wiring ---------------- */
async function init() {
  $('#app-version').textContent = 'v' + (await window.agentApp.version());

  window.agentApp.on('agent:event', handleEvent);
  window.agentApp.on('workspace:changed', (payload) => {
    treeData = payload.tree;
    renderTree(treeData);
    $('#workspace-label').textContent = payload.root;
  });

  // restore last workspace
  const current = await window.agentApp.currentWorkspace();
  if (current) {
    renderTree(current.tree);
    $('#workspace-label').textContent = current.root;
  }

  // buttons
  $('#btn-open').addEventListener('click', () => window.agentApp.openWorkspace());
  $('#btn-refresh').addEventListener('click', () => window.agentApp.refreshWorkspace());
  $('#btn-close-preview').addEventListener('click', () => $('#preview').classList.add('hidden'));
  $('#btn-stop').addEventListener('click', async () => {
    await window.agentApp.stopAgent();
    setStatus('중단 중…', true);
  });
  $('#btn-new-chat').addEventListener('click', () => {
    window.agentApp.clearAgent();
    $('#chat-log').textContent = '';
    toolCards.clear();
    assistantDraft = null;
    $('#chat-empty').style.display = '';
    setStatus('', false);
  });

  // hint chips
  document.querySelectorAll('.hints li').forEach((li) => {
    li.addEventListener('click', () => {
      $('#input').value = li.textContent.replace(/[「」]/g, '');
      $('#input').focus();
    });
  });

  // composer
  const input = $('#input');
  input.addEventListener('input', () => {
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 180) + 'px';
  });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  });
  $('#btn-send').addEventListener('click', send);

  // settings modal
  $('#btn-settings').addEventListener('click', openSettings);
  $('#btn-settings-cancel').addEventListener('click', () =>
    $('#settings-modal').classList.add('hidden'));
  $('#btn-settings-save').addEventListener('click', saveSettings);
}

async function send() {
  const input = $('#input');
  const text = input.value.trim();
  if (!text || running) return;
  input.value = '';
  input.style.height = 'auto';
  try {
    setStatus('생각 중…', true);
    await window.agentApp.startAgent(text);
  } catch (err) {
    setStatus('', false);
    showError(err.message || String(err));
  }
}

/* ---------------- settings ---------------- */
async function openSettings() {
  const s = await window.agentApp.getSettings();
  $('#set-baseurl').value = s.apiBaseUrl || '';
  $('#set-apikey').value = '';
  $('#set-apikey').placeholder = s.apiKeyMasked || 'sk-...';
  $('#set-model').value = s.model || '';
  $('#set-temp').value = s.temperature ?? 0.2;
  $('#set-maxtok').value = s.maxTokens ?? 4096;
  $('#set-autoro').checked = !!s.autoApproveReadonly;
  $('#settings-modal').classList.remove('hidden');
  $('#settings-modal').addEventListener('click', (e) => {
    if (e.target.id === 'settings-modal') $('#settings-modal').classList.add('hidden');
  }, { once: true });
}

async function saveSettings() {
  const patch = {
    apiBaseUrl: $('#set-baseurl').value.trim(),
    model: $('#set-model').value.trim(),
    temperature: parseFloat($('#set-temp').value) || 0,
    maxTokens: parseInt($('#set-maxtok').value, 10) || 4096,
    autoApproveReadonly: $('#set-autoro').checked
  };
  const keyInput = $('#set-apikey').value.trim();
  if (keyInput) patch.apiKey = keyInput; // empty = keep existing
  await window.agentApp.setSettings(patch);
  $('#settings-modal').classList.add('hidden');
}

document.addEventListener('DOMContentLoaded', init);
